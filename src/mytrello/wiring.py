"""Composition root: the one place where concrete classes are wired (09 §9.2 D)."""

import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import override

from mytrello.core.board import Board
from mytrello.core.cards import CardRepository
from mytrello.core.catalog import build_registry
from mytrello.core.events import WriteNotifier
from mytrello.core.pipeline import (
    ActorCheck,
    FileOpener,
    NoSnapshots,
    ProblemReport,
    Services,
    Snapshotter,
)
from mytrello.core.registry import Arguments
from mytrello.core.repository import BoardRepository
from mytrello.domain.actor import Actor
from mytrello.domain.card_id import IdGenerator, RandomIdGenerator
from mytrello.domain.lane import FIXED_LANES
from mytrello.domain.timestamp import Clock, SystemClock
from mytrello.storage.layout import BoardLayout
from mytrello.storage.yaml_store import RuamelDocumentStore

INIT_COMMAND = "Board: Init"


class SystemFileOpener(FileOpener):
    """Opens a file with the Windows default application."""

    @override
    def open(self, path: Path) -> None:
        os.startfile(path)  # type: ignore[attr-defined,unused-ignore]


@dataclass(frozen=True)
class Ports:
    """What an entry point plugs into the core; tests replace clock and ids."""

    report: ProblemReport
    opener: FileOpener = field(default_factory=SystemFileOpener)
    clock: Clock = field(default_factory=SystemClock)
    ids: IdGenerator = field(default_factory=lambda: RandomIdGenerator(random.Random()))
    snapshots: Snapshotter = field(default_factory=NoSnapshots)


def board_at(root: Path, ports: Ports) -> Board:
    """A board facade for the given root, which need not be a board yet (`init`)."""
    board = BoardRepository(BoardLayout(root), RuamelDocumentStore())
    services = Services(
        board=board,
        cards=CardRepository(board),
        clock=ports.clock,
        ids=ports.ids,
        checks=ActorCheck(),
        snapshots=ports.snapshots,
        notifier=WriteNotifier(),
        report=ports.report,
        opener=ports.opener,
    )
    return Board(services, build_registry())


def open_board(root: Path, ports: Ports) -> Board:
    """A board facade for an existing board; missing fixed lanes are recreated."""
    board = board_at(root, ports)
    layout = BoardLayout(root)
    missing = [lane for lane in FIXED_LANES if not layout.lane_directory(lane).is_dir()]
    if missing:
        board.run(INIT_COMMAND, Arguments({}), Actor.HUMAN)
    return board
