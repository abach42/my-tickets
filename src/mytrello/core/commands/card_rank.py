"""Manual order within a lane and the urgent flag (02 §2.4, §2.5)."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import override

from mytrello.core.commands.rules import lane_ranks
from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager
from mytrello.domain.card import Card
from mytrello.domain.errors import MytrelloError, NotAllowedError
from mytrello.domain.ranking import (
    RANK_STEP,
    GroupPosition,
    Neighbours,
    RankMove,
    is_rank_ordered,
    new_neighbours,
    rank_between,
    top_rank,
)
from mytrello.storage.card_document import CardDocument


@dataclass(frozen=True)
class RankCard(WriteCommand):
    """Command: moves a card up, down, to top or to bottom within its group."""

    card: str
    move: RankMove

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        lane = context.services.board.lane(card.lane)
        if not is_rank_ordered(lane.name):
            raise NotAllowedError(f"{lane.name} is ordered by date, not manually")
        lane_cards = context.services.cards.cards(lane)
        writable = [other for other in lane_cards if not other.is_broken]
        group = [other for other in writable if other.is_urgent == card.is_urgent]
        paths = [other.path for other in group]
        position = GroupPosition(paths.index(card.path), len(group))
        neighbours = new_neighbours(self.move, position)
        if neighbours is None:
            context.changes.describe(f"{card.id} unchanged, already at {self.move}")
            return
        _Reorder(context, card, document).stage(writable, neighbours)


type RankMap = dict[Path, int | None]


class _Reorder:
    """Assigns the new rank; renumbers the whole lane if no integer gap is left."""

    def __init__(
        self, context: WriteContext, card: Card, document: CardDocument
    ) -> None:
        self._context = context
        self._card = card
        self._document = document

    def stage(self, lane_cards: Sequence[Card], neighbours: Neighbours) -> None:
        """Stage the writes for the reorder."""
        group = self._group(lane_cards)
        ranks: RankMap = {card.path: card.rank for card in lane_cards}
        rank = _rank_for(group, ranks, neighbours)
        if rank is not None:
            self._stage_card(rank)
            return
        renumbered: RankMap = {
            card.path: RANK_STEP * (index + 1) for index, card in enumerate(lane_cards)
        }
        rank = _rank_for(group, renumbered, neighbours)
        if rank is None:
            raise MytrelloError("no rank gap left after renumbering the lane")
        self._stage_lane(lane_cards, renumbered)
        self._stage_card(rank)

    def _group(self, lane_cards: Sequence[Card]) -> list[Card]:
        return [card for card in lane_cards if card.is_urgent == self._card.is_urgent]

    def _stage_card(self, rank: int) -> None:
        self._document.set_rank(rank)
        CardStager(self._context).stage(self._document, self._card, self._card.path)
        self._context.changes.describe(f"{self._card.id} moved to rank {rank}")

    def _stage_lane(self, lane_cards: Sequence[Card], ranks: RankMap) -> None:
        others = [card for card in lane_cards if card.path != self._card.path]
        for other in others:
            document = self._context.services.cards.document(other)
            document.set_rank(ranks[other.path] or RANK_STEP)
            CardStager(self._context).stage(document, other, other.path)


def _rank_for(
    group: Sequence[Card], ranks: RankMap, neighbours: Neighbours
) -> int | None:
    referenced = [position for position in neighbours if position is not None]
    if any(ranks[group[position].path] is None for position in referenced):
        return None
    above, below = (_rank_at(group, ranks, position) for position in neighbours)
    return rank_between(above, below)


def _rank_at(group: Sequence[Card], ranks: RankMap, position: int | None) -> int | None:
    if position is None:
        return None
    return ranks[group[position].path]


@dataclass(frozen=True)
class SetUrgent(WriteCommand):
    """Command: marks a card urgent (moves it to the top) or clears the flag."""

    card: str
    is_urgent: bool

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        document.set_urgent(self.is_urgent)
        if self.is_urgent:
            lane = context.services.board.lane(card.lane)
            document.set_rank(
                top_rank(lane_ranks(context.services.cards, lane, card.path))
            )
        CardStager(context).stage(document, card, card.path)
        state = {True: "urgent", False: "not urgent"}[self.is_urgent]
        context.changes.describe(f"{card.id} {state}")
