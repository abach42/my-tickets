"""Reading cards from lane directories; display order and card lookup (02 §2.5)."""

from pathlib import Path

from mytrello.core.repository import BoardRepository
from mytrello.domain.card import Card
from mytrello.domain.errors import (
    AmbiguousCardError,
    InvalidValueError,
    NotAllowedError,
    NotFoundError,
    UnparsableFileError,
)
from mytrello.domain.lane import Lane
from mytrello.domain.names import from_file_stem, is_card_file_name, name_key
from mytrello.domain.ranking import ordering_for
from mytrello.storage.card_document import CardDocument


class CardRepository:
    """Repository: the cards of the board as found on disk right now."""

    def __init__(self, board: BoardRepository) -> None:
        self._board = board

    def cards(self, lane: Lane) -> list[Card]:
        """Cards of one lane in display order; broken files included."""
        cards = [self._card(path, lane) for path in card_files(lane)]
        return ordering_for(lane.name).arrange(cards)

    def all_cards(self) -> list[Card]:
        """All cards of the board, lane by lane in display order."""
        return [card for lane in self._board.lanes() for card in self.cards(lane)]

    def card(self, reference: str) -> Card:
        """The card with the given id, or else the one card with exactly that title."""
        cards = self.all_cards()
        by_id = [card for card in cards if str(card.id) == reference.upper()]
        by_title = [
            card for card in cards if name_key(card.title) == name_key(reference)
        ]
        matches = by_id or by_title
        if not matches:
            raise NotFoundError(f"card {reference!r} not found")
        if len(matches) > 1:
            raise AmbiguousCardError(f"card {reference!r} matches {len(matches)} cards")
        return matches[0]

    def document(self, card: Card) -> CardDocument:
        """The card's file, re-read right now for changing it; broken files raise."""
        document = CardDocument(self._board.store.read(card.path))
        try:
            document.to_card(card.title, card.lane, card.path)
        except InvalidValueError as error:
            raise UnparsableFileError.of(card.path, str(error)) from error
        return document

    def writable(self, reference: str) -> tuple[Card, CardDocument]:
        """Resolve a card and re-read it for a write; broken cards are refused."""
        card = self.card(reference)
        if card.is_broken:
            raise NotAllowedError(f"card file is broken, fix it first: {card.error}")
        document = self.document(card)
        title, lane, path = card.title, card.lane, card.path
        return document.to_card(title, lane, path), document

    def _card(self, path: Path, lane: Lane) -> Card:
        title = from_file_stem(path.stem)
        try:
            return self.document(Card(title, lane.name, path)).to_card(
                title, lane.name, path
            )
        except UnparsableFileError as error:
            return Card(title, lane.name, path, error=error.details)


def card_files(lane: Lane) -> list[Path]:
    """Card files of a lane directory; other files and directories are ignored."""
    if not lane.directory.is_dir():
        return []
    entries = lane.directory.iterdir()
    return [path for path in entries if path.is_file() and is_card_file_name(path.name)]


def nested_directories(lane: Lane) -> list[Path]:
    """Subdirectories inside a lane; ignored, but reported by `check`."""
    if not lane.directory.is_dir():
        return []
    return [path for path in lane.directory.iterdir() if path.is_dir()]
