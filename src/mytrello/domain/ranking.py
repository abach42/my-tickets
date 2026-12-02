"""Display order and manual order of cards within a lane (02 §2.4, §2.5)."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, override

from mytrello.domain.card import Card
from mytrello.domain.lane import DONE
from mytrello.domain.names import name_key

RANK_STEP = 1000
RECENT_LIMIT = 20
MIN_GAP = 2
type Neighbours = tuple[int | None, int | None]


class CardOrdering(Protocol):
    """Strategy: how the cards of a lane are ordered for display."""

    def arrange(self, cards: Sequence[Card]) -> list[Card]:
        """Return the cards in display order."""
        ...


class RankOrdering(CardOrdering):
    """Urgent cards first, then the others; each group by rank, ties by title."""

    @override
    def arrange(self, cards: Sequence[Card]) -> list[Card]:
        return sorted(cards, key=_rank_key)


class RecentFirstOrdering(CardOrdering):
    """`Done`: newest `updated` first; rank is ignored."""

    @override
    def arrange(self, cards: Sequence[Card]) -> list[Card]:
        by_title = sorted(cards, key=lambda card: name_key(card.title))
        return sorted(by_title, key=lambda card: str(card.updated or ""), reverse=True)


def _rank_key(card: Card) -> tuple[bool, float, str]:
    rank: float = math.inf
    if card.rank is not None:
        rank = card.rank
    return (not card.is_urgent, rank, name_key(card.title))


ORDERINGS: dict[str, CardOrdering] = {name_key(DONE): RecentFirstOrdering()}


def ordering_for(lane: str) -> CardOrdering:
    """The display ordering of the given lane."""
    return ORDERINGS.get(name_key(lane), RankOrdering())


def is_rank_ordered(lane: str) -> bool:
    """Whether manual order applies in the lane (`Done` is ordered by date)."""
    return name_key(lane) not in ORDERINGS


def recent_cards(lane: str, cards: Sequence[Card]) -> list[Card]:
    """Cards a lane shows: all, but only the newest 20 in `Done` (D-20)."""
    if is_rank_ordered(lane):
        return list(cards)
    return list(cards[:RECENT_LIMIT])


def bottom_rank(ranks: Sequence[int]) -> int:
    """Rank that places a card at the bottom of a lane with the given ranks."""
    return max(ranks, default=0) + RANK_STEP


def top_rank(ranks: Sequence[int]) -> int:
    """Rank that places a card at the top of a lane with the given ranks."""
    if not ranks:
        return RANK_STEP
    return min(ranks) - RANK_STEP


def rank_between(above: int | None, below: int | None) -> int | None:
    """Rank between two neighbours; None if no integer gap is left."""
    if below is None:
        return (above or 0) + RANK_STEP
    if above is None:
        return below - RANK_STEP
    if below - above < MIN_GAP:
        return None
    return (above + below) // 2


class RankMove(StrEnum):
    """Direction of a manual reorder within the card's group."""

    UP = "up"
    DOWN = "down"
    TOP = "top"
    BOTTOM = "bottom"


@dataclass(frozen=True)
class GroupPosition:
    """Position of a card inside its group (urgent or not) of a lane."""

    index: int
    count: int

    @property
    def is_first(self) -> bool:
        """Whether the card is at the top of its group."""
        return self.index == 0

    @property
    def is_last(self) -> bool:
        """Whether the card is at the bottom of its group."""
        return self.index == self.count - 1

    def existing(self, position: int) -> int | None:
        """The position if it lies inside the group, else None."""
        if 0 <= position < self.count:
            return position
        return None


def _up(position: GroupPosition) -> Neighbours | None:
    if position.is_first:
        return None
    return (position.existing(position.index - 2), position.index - 1)


def _down(position: GroupPosition) -> Neighbours | None:
    if position.is_last:
        return None
    return (position.index + 1, position.existing(position.index + 2))


def _top(position: GroupPosition) -> Neighbours | None:
    if position.is_first:
        return None
    return (None, 0)


def _bottom(position: GroupPosition) -> Neighbours | None:
    if position.is_last:
        return None
    return (position.count - 1, None)


NEIGHBOUR_FINDERS: dict[RankMove, Callable[[GroupPosition], Neighbours | None]] = {
    RankMove.UP: _up,
    RankMove.DOWN: _down,
    RankMove.TOP: _top,
    RankMove.BOTTOM: _bottom,
}


def new_neighbours(move: RankMove, position: GroupPosition) -> Neighbours | None:
    """Positions of the new neighbours in the group; None if the card cannot move."""
    return NEIGHBOUR_FINDERS[move](position)


def placed_rank(ranks: Sequence[int], is_at_top: bool) -> int:
    """Rank for a card entering a lane: bottom by default, top on request."""
    placements = {True: top_rank, False: bottom_rank}
    return placements[is_at_top](ranks)
