"""*Board: Edit labels*: define, rename, recolor and delete labels (02 §2.3)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager, stage_board
from mytrello.domain.errors import AlreadyExistsError, NotFoundError
from mytrello.domain.names import validate_label_name
from mytrello.domain.settings import BoardSettings, parse_color

type LabelEdit = Callable[[tuple[str, ...]], list[str]]


@dataclass(frozen=True)
class DefineLabel(WriteCommand):
    """Command: defines a new label with a palette color."""

    name: str
    color: str

    @override
    def _validate(self) -> None:
        validate_label_name(self.name)
        parse_color(self.color)

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        if board.settings().defines(self.name):
            raise AlreadyExistsError(f"label {self.name!r} is already defined")
        document = board.board_document()
        document.set_label(self.name, parse_color(self.color))
        stage_board(context, document)
        context.changes.describe(f"label {self.name} defined ({self.color})")


@dataclass(frozen=True)
class RecolorLabel(WriteCommand):
    """Command: changes the color of a label."""

    name: str
    color: str

    @override
    def _validate(self) -> None:
        parse_color(self.color)

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        ensure_defined(board.settings(), self.name)
        document = board.board_document()
        document.set_label(self.name, parse_color(self.color))
        stage_board(context, document)
        context.changes.describe(f"label {self.name} recolored ({self.color})")


@dataclass(frozen=True)
class RenameLabel(WriteCommand):
    """Command: renames a label on the board and on all cards."""

    name: str
    new_name: str

    @override
    def _validate(self) -> None:
        validate_label_name(self.new_name)

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        settings = board.settings()
        ensure_defined(settings, self.name)
        if settings.defines(self.new_name):
            raise AlreadyExistsError(f"label {self.new_name!r} is already defined")
        document = board.board_document()
        document.rename_label(self.name, self.new_name)
        stage_board(context, document)
        count = stage_cards(context, self.name, self._rename)
        context.changes.describe(f"label {self.name} renamed, {count} cards updated")

    def _rename(self, labels: tuple[str, ...]) -> list[str]:
        return [_replaced(label, self.name, self.new_name) for label in labels]


@dataclass(frozen=True)
class DeleteLabel(WriteCommand):
    """Command: deletes a label from the board and from all cards."""

    name: str

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        ensure_defined(board.settings(), self.name)
        document = board.board_document()
        document.remove_label(self.name)
        stage_board(context, document)
        count = stage_cards(context, self.name, self._remove)
        context.changes.describe(f"label {self.name} deleted, {count} cards updated")

    def _remove(self, labels: tuple[str, ...]) -> list[str]:
        return [label for label in labels if label != self.name]


def ensure_defined(settings: BoardSettings, name: str) -> None:
    """Raise if the label is not defined on the board."""
    if settings.defines(name):
        return
    raise NotFoundError(f"label {name!r} is not defined on the board")


def stage_cards(context: WriteContext, label: str, edit: LabelEdit) -> int:
    """Stage the label edit on every readable card carrying the label."""
    cards = context.services.cards
    carrying = [card for card in cards.all_cards() if label in card.labels]
    writable = [card for card in carrying if not card.is_broken]
    for card in writable:
        document = cards.document(card)
        document.set_labels(edit(card.labels))
        CardStager(context).stage(document, card, card.path)
    return len(writable)


def _replaced(label: str, old: str, new: str) -> str:
    if label == old:
        return new
    return label
