"""Card ids: 4 characters of Crockford base32, unique per board."""

import random
from collections.abc import Set
from dataclasses import dataclass
from typing import Protocol, override

from mytrello.domain.errors import InvalidValueError

CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ID_LENGTH = 4


def is_card_id(text: str) -> bool:
    """Whether the text has the form of a card id."""
    has_length = len(text) == ID_LENGTH
    return has_length and all(character in CROCKFORD_ALPHABET for character in text)


@dataclass(frozen=True)
class CardId:
    """Stable id of a card; survives rename and move."""

    value: str

    def __post_init__(self) -> None:
        if is_card_id(self.value):
            return
        raise InvalidValueError(f"invalid card id {self.value!r}")

    @override
    def __str__(self) -> str:
        return self.value


class IdGenerator(Protocol):
    """Factory Method: creates a new card id that is not taken yet."""

    def new_id(self, taken: Set[CardId]) -> CardId:
        """Return an id not contained in `taken`."""
        ...


class RandomIdGenerator(IdGenerator):
    """Generates random ids; the random source is injected so tests are repeatable."""

    def __init__(self, source: random.Random) -> None:
        self._source = source

    @override
    def new_id(self, taken: Set[CardId]) -> CardId:
        candidate = self._candidate()
        while candidate in taken:
            candidate = self._candidate()
        return candidate

    def _candidate(self) -> CardId:
        characters = self._source.choices(CROCKFORD_ALPHABET, k=ID_LENGTH)
        return CardId("".join(characters))
