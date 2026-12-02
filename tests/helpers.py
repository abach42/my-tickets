"""Test doubles and helpers shared by the tests."""

from collections.abc import Sequence, Set
from pathlib import Path

from mytrello.core.board import Board
from mytrello.core.events import WriteEvent
from mytrello.core.pipeline import FileOpener, Problem, ProblemReport
from mytrello.core.registry import Arguments, ArgumentValue
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId, IdGenerator
from mytrello.domain.timestamp import Clock, Timestamp

START = Timestamp("2026-12-02 10:15")


class FixedClock(Clock):
    def __init__(self) -> None:
        self.current = START

    def now(self) -> Timestamp:
        return self.current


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
