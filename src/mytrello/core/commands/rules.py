"""Board-wide rules shared by several commands."""

from collections.abc import Iterable
from pathlib import Path

from mytrello.core.cards import CardRepository
from mytrello.core.repository import BoardRepository
from mytrello.domain.errors import AlreadyExistsError, InvalidValueError, NotFoundError
from mytrello.domain.lane import Lane
from mytrello.domain.names import name_key, validate_label_name
from mytrello.domain.settings import BoardSettings


def ensure_unique_title(cards: CardRepository, title: str, own: Path | None) -> None:
    """Titles are unique within the board, case-insensitive (02 §2.2)."""
    for card in cards.all_cards():
        if name_key(card.title) == name_key(title) and card.path != own:
            raise AlreadyExistsError(f"a card titled {card.title!r} already exists")


def ensure_unique_lane(board: BoardRepository, name: str) -> None:
    """Lane names are unique within the board, case-insensitive."""
    taken = [
        lane.name for lane in board.lanes() if name_key(lane.name) == name_key(name)
    ]
    if not taken:
        return
    raise AlreadyExistsError(f"a lane named {taken[0]!r} already exists")


def ensure_labels_defined(settings: BoardSettings, labels: Iterable[str]) -> None:
    """Only labels defined in `.board.yaml` may be put on a card."""
    for label in labels:
        validate_label_name(label)
        if not settings.defines(label):
            raise NotFoundError(f"label {label!r} is not defined on the board")


def ensure_text(text: str, what: str) -> None:
    """Free texts that make up an entry must not be empty."""
    if text.strip():
        return
    raise InvalidValueError(f"{what} must not be empty")


def lane_ranks(cards: CardRepository, lane: Lane, own: Path | None) -> list[int]:
    """Ranks of the cards in a lane, without the given card."""
    others = [card for card in cards.cards(lane) if card.path != own]
    return [card.rank for card in others if card.rank is not None]
