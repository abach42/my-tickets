"""`check`: problems of a board (01 §1.1, 02 §2.3, 04 §4.2, §4.4)."""

from collections import defaultdict
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from typing import Protocol, override

from mytrello.core.cards import nested_directories
from mytrello.core.pipeline import Problem, Services
from mytrello.domain.card import Card
from mytrello.domain.errors import FileProblem, UnparsableFileError
from mytrello.domain.lane import Lane
from mytrello.domain.names import name_key
from mytrello.domain.settings import BoardSettings


@dataclass(frozen=True)
class BoardScan:
    """Everything the inspections look at, read once."""

    settings: BoardSettings
    board_problem: FileProblem | None
    lanes: list[Lane]
    cards: list[Card]


class Inspection(Protocol):
    """Strategy: one kind of problem to look for."""

    def problems(self, scan: BoardScan) -> list[Problem]:
        """Problems of this kind found in the scan."""
        ...


class BrokenFiles(Inspection):
    """Files that do not parse or have invalid content, with line and column."""

    @override
    def problems(self, scan: BoardScan) -> list[Problem]:
        found = [scan.board_problem]
        found.extend(lane.error for lane in scan.lanes)
        found.extend(card.error for card in scan.cards)
        return [_problem(item) for item in found if item is not None]


class NestedDirectories(Inspection):
    """Subdirectories inside lanes; they are ignored by the tool."""

    @override
    def problems(self, scan: BoardScan) -> list[Problem]:
        nested = [path for lane in scan.lanes for path in nested_directories(lane)]
        return [
            Problem(str(path), "directory inside a lane is ignored") for path in nested
        ]


class DuplicateTitles(Inspection):
    """Titles must be unique within the board, case-insensitive."""

    @override
    def problems(self, scan: BoardScan) -> list[Problem]:
        groups = _duplicates(scan.cards, lambda card: name_key(card.title))
        return [_duplicate(card, "title", card.title) for card in groups]


class DuplicateIds(Inspection):
    """Ids must be unique within the board."""

    @override
    def problems(self, scan: BoardScan) -> list[Problem]:
        with_id = [card for card in scan.cards if card.id is not None]
        groups = _duplicates(with_id, lambda card: card.id)
        return [_duplicate(card, "id", str(card.id)) for card in groups]


class UndefinedLabels(Inspection):
    """Labels on cards that are not defined in `.board.yaml` (shown gray)."""

    @override
    def problems(self, scan: BoardScan) -> list[Problem]:
        return [
            Problem(str(card.path), f"label {label!r} is not defined on the board")
            for card in scan.cards
            for label in card.labels
            if not scan.settings.defines(label)
        ]


INSPECTIONS: tuple[Inspection, ...] = (
    BrokenFiles(),
    NestedDirectories(),
    DuplicateTitles(),
    DuplicateIds(),
    UndefinedLabels(),
)


class BoardInspector:
    """Runs all inspections over a fresh scan of the board."""

    def __init__(self, services: Services) -> None:
        self._services = services

    def problems(self) -> list[Problem]:
        """All problems of the board, inspection by inspection."""
        scan = self._scan()
        return [problem for check in INSPECTIONS for problem in check.problems(scan)]

    def _scan(self) -> BoardScan:
        board = self._services.board
        return BoardScan(
            settings=board.settings(),
            board_problem=_board_problem(self._services),
            lanes=board.lanes(),
            cards=self._services.cards.all_cards(),
        )


def _board_problem(services: Services) -> FileProblem | None:
    try:
        services.board.board_document()
    except UnparsableFileError as error:
        return error.details
    return None


def _problem(found: FileProblem) -> Problem:
    return Problem(str(found.location), found.problem)


def _duplicates(cards: Sequence[Card], key: Callable[[Card], Hashable]) -> list[Card]:
    groups: dict[Hashable, list[Card]] = defaultdict(list)
    for card in cards:
        groups[key(card)].append(card)
    return [card for group in groups.values() if len(group) > 1 for card in group]


def _duplicate(card: Card, what: str, value: str) -> Problem:
    return Problem(str(card.path), f"duplicate {what} {value!r}")
