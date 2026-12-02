"""Staging of writes: card files with tool-kept fields, board and lane files."""

from pathlib import Path

from mytrello.core.pipeline import WriteContext
from mytrello.domain.card import Card
from mytrello.domain.lane import Lane
from mytrello.domain.ranking import bottom_rank
from mytrello.storage.board_document import BoardDocument
from mytrello.storage.card_document import CardDocument
from mytrello.storage.changeset import WriteDocument
from mytrello.storage.lane_document import LaneDocument


class CardStager:
    """Stages a card file: fills id, rank, created; sets updated; fixes key order."""

    def __init__(self, context: WriteContext) -> None:
        self._context = context
        self._services = context.services

    def stage(self, document: CardDocument, card: Card, path: Path) -> None:
        """Stage writing the document of `card` to `path` (its new place if moved)."""
        current = document.to_card(card.title, card.lane, path)
        self._complete(document, current)
        document.set_updated(self._services.clock.now())
        document.normalise()
        self._context.changes.add(WriteDocument(path, document.document))

    def _complete(self, document: CardDocument, card: Card) -> None:
        if card.id is None:
            taken = {other.id for other in self._services.cards.all_cards() if other.id}
            document.set_id(self._services.ids.new_id(taken))
        if card.rank is None:
            document.set_rank(bottom_rank(self._lane_ranks(card)))
        document.set_created(card.created or self._services.clock.now())

    def _lane_ranks(self, card: Card) -> list[int]:
        lane = self._services.board.lane(card.lane)
        others = self._services.cards.cards(lane)
        return [other.rank for other in others if other.rank is not None]


def stage_board(context: WriteContext, document: BoardDocument) -> None:
    """Stage writing `.board.yaml`."""
    path = context.services.board.layout.board_file
    context.changes.add(WriteDocument(path, document.document))


def stage_lane_file(context: WriteContext, lane: Lane, document: LaneDocument) -> None:
    """Stage writing `.lane.yaml` of a lane."""
    path = context.services.board.layout.lane_file(lane.directory)
    context.changes.add(WriteDocument(path, document.document))
