"""What the board view shows, read once per reload from the `Board` facade."""

from collections.abc import Iterator
from dataclasses import dataclass

from mytrello.core.board import Board
from mytrello.domain.card import Card
from mytrello.domain.lane import Lane
from mytrello.domain.settings import BoardSettings
from mytrello.session.proposal import Proposal


@dataclass(frozen=True)
class LaneView:
    """One lane with all its cards in display order."""

    lane: Lane
    cards: tuple[Card, ...]
    is_collapsed: bool


@dataclass(frozen=True)
class BoardSnapshot:
    """Immutable picture of the board: lanes, settings and pending AI proposals."""

    lanes: tuple[LaneView, ...]
    settings: BoardSettings
    proposals: tuple[Proposal, ...] = ()

    def all_cards(self) -> Iterator[Card]:
        """Every card of every lane, lane by lane."""
        for view in self.lanes:
            yield from view.cards


def take_snapshot(board: Board) -> BoardSnapshot:
    """Read lanes, cards and settings from the board."""
    settings = board.settings()
    lanes = tuple(
        LaneView(lane, tuple(board.cards(lane)), settings.is_collapsed(lane.name))
        for lane in board.lanes()
    )
    return BoardSnapshot(lanes, settings)


def card_key(card: Card) -> str:
    """Stable key of a card in the view: its id; broken cards have only a file."""
    if card.id is None:
        return card.path.name
    return str(card.id)


def card_reference(card: Card) -> str:
    """How commands address the card: its id; broken cards by exact title."""
    if card.id is None:
        return card.title
    return str(card.id)
