"""Composition root: the one place where concrete classes are wired (09 §9.2 D)."""

import os
import random
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import override

from mytrello.core.autonomy import LaneAutonomyCheck
from mytrello.core.board import Board
from mytrello.core.cards import CardRepository
from mytrello.core.catalog import build_registry
from mytrello.core.events import WriteNotifier
from mytrello.core.hooks import (
    AskHooks,
    Launch,
    Launcher,
    MoveHooks,
    TimerHooks,
)
from mytrello.core.pipeline import (
    ActorCheck,
    FileOpener,
    ProblemReport,
    Services,
    Snapshotters,
)
from mytrello.core.registry import Arguments
from mytrello.core.repository import BoardRepository
from mytrello.domain.actor import Actor
from mytrello.domain.card_id import IdGenerator, RandomIdGenerator
from mytrello.domain.checks import chain
from mytrello.domain.lane import FIXED_LANES
from mytrello.domain.timestamp import Clock, SystemClock
from mytrello.session.bridge import SessionBridge
from mytrello.session.files import SessionFiles
from mytrello.session.heartbeat import SystemTicker, Ticker
from mytrello.storage.layout import BoardLayout
from mytrello.storage.yaml_store import RuamelDocumentStore
from mytrello.undo.files import TRASH_DIRECTORY, UNDO_DIRECTORY, UndoFiles
from mytrello.undo.policy import AiWrites, HumanCardDeletions
from mytrello.undo.store import UndoStore

INIT_COMMAND = "Board: Init"
LOG_ENCODING = "utf-8"
NO_WINDOW = "CREATE_NO_WINDOW"


class SystemFileOpener(FileOpener):
    """Opens a file with the Windows default application."""

    @override
    def open(self, path: Path) -> None:
        os.startfile(path)  # type: ignore[attr-defined,unused-ignore]


class ProcessLauncher(Launcher):
    """Starts a hook through the shell in the background; output appended to its log."""

    @override
    def launch(self, launch: Launch) -> None:
        launch.log.parent.mkdir(parents=True, exist_ok=True)
        with launch.log.open("a", encoding=LOG_ENCODING) as log:
            log.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} {launch.command}\n")
            log.flush()
            # The shell runs the user's own command line from `.board.yaml`.
            subprocess.Popen(
                launch.command,
                shell=True,
                env={**os.environ, **launch.environment},
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, NO_WINDOW, 0),
            )


@dataclass(frozen=True)
class Ports:
    """What an entry point plugs into the core; tests replace clock and ids."""

    report: ProblemReport
    opener: FileOpener = field(default_factory=SystemFileOpener)
    clock: Clock = field(default_factory=SystemClock)
    ids: IdGenerator = field(default_factory=lambda: RandomIdGenerator(random.Random()))
    ticker: Ticker = field(default_factory=SystemTicker)
    launcher: Launcher = field(default_factory=ProcessLauncher)


def board_at(root: Path, ports: Ports) -> Board:
    """A board facade for the given root, which need not be a board yet (`init`)."""
    board = BoardRepository(BoardLayout(root), RuamelDocumentStore())
    cards = CardRepository(board)
    services = Services(
        board=board,
        cards=cards,
        clock=ports.clock,
        ids=ports.ids,
        checks=chain([ActorCheck(), LaneAutonomyCheck(board, cards)]),
        snapshots=Snapshotters((undo_store(root, ports), trash_store(root, ports))),
        notifier=WriteNotifier(),
        report=ports.report,
        opener=ports.opener,
    )
    facade = Board(services, build_registry())
    facade.subscribe(MoveHooks(board, ports.launcher))
    facade.subscribe(AskHooks(board, ports.launcher))
    return facade


def open_board(root: Path, ports: Ports) -> Board:
    """A board facade for an existing board; missing fixed lanes are recreated."""
    board = board_at(root, ports)
    layout = BoardLayout(root)
    missing = [lane for lane in FIXED_LANES if not layout.lane_directory(lane).is_dir()]
    if missing:
        board.run(INIT_COMMAND, Arguments({}), Actor.HUMAN)
    return board


def session_bridge(root: Path, ports: Ports) -> SessionBridge:
    """The co-pilot session bridge of the board at `root` (07 §7.2)."""
    files = SessionFiles(BoardLayout(root).tool_directory, RuamelDocumentStore())
    return SessionBridge(files, ports.ticker)


def timer_hooks(root: Path, ports: Ports) -> TimerHooks:
    """The periodic hooks of the board at `root`, started by the TUI (D-57)."""
    board = BoardRepository(BoardLayout(root), RuamelDocumentStore())
    return TimerHooks(board, ports.launcher)


def undo_store(root: Path, ports: Ports) -> UndoStore:
    """The undo store of the AI writes on the board at `root` (07 §7.6)."""
    directory = BoardLayout(root).tool_directory / UNDO_DIRECTORY
    files = UndoFiles(root, directory, RuamelDocumentStore())
    return UndoStore(files, ports.clock, AiWrites())


def trash_store(root: Path, ports: Ports) -> UndoStore:
    """The cards the human deleted on the board at `root`, restorable (D-56)."""
    directory = BoardLayout(root).tool_directory / TRASH_DIRECTORY
    files = UndoFiles(root, directory, RuamelDocumentStore())
    return UndoStore(files, ports.clock, HumanCardDeletions())
