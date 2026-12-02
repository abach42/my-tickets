"""Labels and description of a card (02 §2.3, §2.6)."""

from dataclasses import dataclass
from typing import override

from mytrello.core.commands.rules import ensure_labels_defined
from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager
from mytrello.domain.names import validate_label_name


@dataclass(frozen=True)
class ChangeLabels(WriteCommand):
    """Command: adds and removes labels of a card; added labels must be defined."""

    card: str
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()

    @override
    def _validate(self) -> None:
        for label in (*self.added, *self.removed):
            validate_label_name(label)

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        ensure_labels_defined(context.services.board.settings(), self.added)
        kept = [label for label in card.labels if label not in self.removed]
        labels = list(dict.fromkeys([*kept, *self.added]))
        document.set_labels(labels)
        CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{card.id} labels: {', '.join(labels) or '-'}")


@dataclass(frozen=True)
class EditDescription(WriteCommand):
    """Command: replaces the description of a card."""

    card: str
    text: str

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        document.set_description(self.text)
        CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{card.id} description updated")
