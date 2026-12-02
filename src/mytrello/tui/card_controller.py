"""Model of the card view: the open card, looked up in the board view's snapshot."""

from typing import override

from mytrello.core.registry import Arguments
from mytrello.domain.card import Card
from mytrello.domain.errors import NotFoundError
from mytrello.tui.context import BoardAccess
from mytrello.tui.controller import BoardController
from mytrello.tui.snapshot import BoardSnapshot, LaneView, card_key


class CardController(BoardAccess):
    """The open card counts as selected; writes and reloads go to the board model."""

    def __init__(self, board: BoardController, key: str) -> None:
        self._board = board
        self._key = key

    @property
    @override
    def snapshot(self) -> BoardSnapshot:
        return self._board.snapshot

    @override
    def selected_card(self) -> Card | None:
        cards = [
            card for card in self.snapshot.all_cards() if card_key(card) == self._key
        ]
        return next(iter(cards), None)

    @override
    def selected_lane(self) -> LaneView:
        card = self.card()
        lanes = [view for view in self.snapshot.lanes if view.lane.name == card.lane]
        if not lanes:
            raise NotFoundError(f"lane {card.lane!r} not found")
        return lanes[0]

    @override
    def run(self, command: str, arguments: Arguments) -> None:
        self._board.run(command, arguments)

    def card(self) -> Card:
        """The open card; it may have been deleted in the meantime."""
        card = self.selected_card()
        if card is None:
            raise NotFoundError(f"card {self._key} not found")
        return card

    def is_open(self) -> bool:
        """Whether the card still exists."""
        return self.selected_card() is not None

    def reload(self) -> None:
        """Read the board again."""
        self._board.reload()

    def switch_to(self, card: Card) -> None:
        """Show another card."""
        self._key = card_key(card)
