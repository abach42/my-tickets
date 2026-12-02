"""Which cards a listing shows: all, one label, or only urgent ones."""

from dataclasses import dataclass

from mytrello.domain.card import Card
from mytrello.domain.names import name_key


@dataclass(frozen=True)
class CardFilter:
    """Filter of `mt board` and of the TUI board view: all, one label, or urgent."""

    label: str | None = None
    is_urgent_only: bool = False

    def accepts(self, card: Card) -> bool:
        """Whether the card passes the filter."""
        if self.is_urgent_only and not card.is_urgent:
            return False
        if self.label is None:
            return True
        return name_key(self.label) in {name_key(label) for label in card.labels}
