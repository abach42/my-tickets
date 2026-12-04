"""Test doubles and helpers shared by the tests."""

from collections.abc import Callable, Sequence, Set
from datetime import datetime, timedelta
from pathlib import Path

from mytrello.core.board import Board
from mytrello.core.events import WriteEvent
from mytrello.core.hooks import Launch
from mytrello.core.pipeline import FileOpener, Problem, ProblemReport
from mytrello.core.registry import Arguments, ArgumentValue
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId, IdGenerator
from mytrello.domain.timestamp import Clock, Timestamp
from mytrello.session.bridge import SessionBridge
from mytrello.session.files import SessionFiles
from mytrello.storage.yaml_store import RuamelDocumentStore

START = Timestamp("2026-12-02 10:15")


class FixedClock(Clock):
    def __init__(self) -> None:
        self.current = START

    def now(self) -> Timestamp:
        return self.current


class FixedTicker:
    """Time passes only when told to; `wait` runs the hooks (the TUI's side)."""

    def __init__(self) -> None:
        self.current = datetime(2026, 12, 2, 10, 15, 0)
        self.hooks: list[Callable[[], None]] = []
        self.waited = 0.0

    def now(self) -> datetime:
        return self.current

    def wait(self, seconds: float) -> None:
        self.waited += seconds
        self.advance(seconds)
        for hook in self.hooks:
            hook()

    def advance(self, seconds: float) -> None:
        self.current += timedelta(seconds=seconds)


class FixedStopwatch:
    """Monotonic seconds that pass only when told to."""

    def __init__(self) -> None:
        self.current = 1000.0

    def seconds(self) -> float:
        return self.current

    def advance(self, seconds: float) -> None:
        self.current += seconds


class SequenceIds(IdGenerator):
    def __init__(self) -> None:
        self.count = 0

    def new_id(self, taken: Set[CardId]) -> CardId:
        self.count += 1
        candidate = CardId(f"T{self.count:03d}")
        if candidate in taken:
            return self.new_id(taken)
        return candidate


class RecordingReport(ProblemReport):
    def __init__(self) -> None:
        self.shown: list[Problem] = []

    def show(self, problems: Sequence[Problem]) -> None:
        self.shown.extend(problems)


class RecordingLauncher:
    def __init__(self) -> None:
        self.launched: list[Launch] = []

    def launch(self, launch: Launch) -> None:
        self.launched.append(launch)


class RecordingOpener(FileOpener):
    def __init__(self) -> None:
        self.opened: list[Path] = []

    def open(self, path: Path) -> None:
        self.opened.append(path)


class RecordingListener:
    def __init__(self) -> None:
        self.events: list[WriteEvent] = []

    def on_write(self, event: WriteEvent) -> None:
        self.events.append(event)


def run(board: Board, command: str, /, **values: ArgumentValue) -> None:
    board.run(command, Arguments(values), Actor.HUMAN)


def run_as_ai(board: Board, command: str, /, **values: ArgumentValue) -> None:
    board.run(command, Arguments(values), Actor.AI)


def new_card(board: Board, title: str, lane: str = "Backlog") -> Card:
    run(board, "Card: New", title=title, lane=lane)
    return board.card(title)


def titles(board: Board, lane: str) -> list[str]:
    return [card.title for card in board.cards(board.lane(lane))]


def raw(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def bridge_of(root: Path, ticker: FixedTicker) -> SessionBridge:
    files = SessionFiles(root / ".mt", RuamelDocumentStore())
    return SessionBridge(files, ticker)
