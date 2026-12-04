"""Creating, renaming, moving and deleting cards (02 §2.2, §2.5, §2.6)."""

from dataclasses import dataclass
from typing import override

from mytrello.core.commands.rules import (
    ensure_labels_defined,
    ensure_unique_title,
    lane_ranks,
)
from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager
from mytrello.domain.card import Card
from mytrello.domain.errors import NotAllowedError
from mytrello.domain.hooks import CardMove
from mytrello.domain.lane import Side
from mytrello.domain.names import Title, name_key, validate_title
from mytrello.domain.ranking import placed_rank
from mytrello.storage.card_document import CardDocument
from mytrello.storage.changeset import DeleteFile, MovePath
from mytrello.storage.yaml_store import YamlDocument


@dataclass(frozen=True)
class NewCardOptions:
    """Optional settings of a new card."""

    labels: tuple[str, ...] = ()
    is_urgent: bool = False
    is_at_top: bool = False
    description: str = ""


@dataclass(frozen=True)
class NewCard(WriteCommand):
    """Command: creates a card at the bottom (or top) of a lane."""

    title: str
    lane: str
    options: NewCardOptions = NewCardOptions()

    @override
    def _validate(self) -> None:
        validate_title(self.title)

    @override
    def _apply(self, context: WriteContext) -> None:
        services = context.services
        lane = services.board.lane(self.lane)
        ensure_unique_title(services.cards, self.title, None)
        ensure_labels_defined(services.board.settings(), self.options.labels)
        document = CardDocument(YamlDocument())
        ranks = lane_ranks(services.cards, lane, None)
        document.set_rank(placed_rank(ranks, self.options.is_at_top))
        document.set_labels(self.options.labels)
        document.set_urgent(self.options.is_urgent)
        document.set_description(self.options.description)
        path = lane.directory / Title(self.title).file_name
        CardStager(context).stage(document, Card(self.title, lane.name, path), path)
        card_id = document.to_card(self.title, lane.name, path).id
        context.changes.describe(f"{card_id} created in {lane.name}")


@dataclass(frozen=True)
class RenameCard(WriteCommand):
    """Command: gives a card a new title, i.e. renames its file; the id stays."""

    card: str
    title: str

    @override
    def _validate(self) -> None:
        validate_title(self.title)

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        ensure_unique_title(context.services.cards, self.title, card.path)
        target = card.path.with_name(Title(self.title).file_name)
        context.changes.add(MovePath(card.path, target))
        CardStager(context).stage(document, card, target)
        context.changes.describe(f"{card.id} renamed to {self.title}")


@dataclass(frozen=True)
class MoveCard(WriteCommand):
    """Command: moves a card to another lane, at the bottom (or top)."""

    card: str
    lane: str
    is_at_top: bool = False

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        stage_move(context, MoveRequest(card, document, self.lane), self.is_at_top)


@dataclass(frozen=True)
class MoveCardSideways(WriteCommand):
    """Command: moves a card to the neighbouring lane."""

    card: str
    side: Side

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        names = [lane.name for lane in context.services.board.lanes()]
        target = names.index(card.lane) + self.side
        if not 0 <= target < len(names):
            message = f"there is no lane to the {self.side.name.lower()} of {card.lane}"
            raise NotAllowedError(message)
        stage_move(context, MoveRequest(card, document, names[target]), False)


@dataclass(frozen=True)
class DeleteCard(WriteCommand):
    """Command: deletes a card file (human only, confirmed by the surface)."""

    card: str

    @override
    def _apply(self, context: WriteContext) -> None:
        card = context.services.cards.card(self.card)
        context.changes.add(DeleteFile(card.path))
        context.changes.describe(f"{card.id or card.title} deleted")


@dataclass(frozen=True)
class MoveRequest:
    """A card, its re-read document and the lane it should move to."""

    card: Card
    document: CardDocument
    lane: str


def stage_move(context: WriteContext, request: MoveRequest, is_at_top: bool) -> None:
    """Stage moving a card into another lane, placed at bottom or top."""
    services = context.services
    card = request.card
    lane = services.board.lane(request.lane)
    if name_key(lane.name) == name_key(card.lane):
        context.changes.describe(f"{card.id} already in {lane.name}")
        return
    ranks = lane_ranks(services.cards, lane, card.path)
    request.document.set_rank(placed_rank(ranks, is_at_top))
    target = lane.directory / card.path.name
    context.changes.add(MovePath(card.path, target))
    CardStager(context).stage(request.document, card, target)
    move = CardMove(str(card.id), card.title, card.lane, lane.name)
    context.changes.record_move(move)
    context.changes.describe(f"{card.id} moved {card.lane} -> {lane.name}")
