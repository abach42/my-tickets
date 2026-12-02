import random

import pytest

from mytrello.domain.card_id import CROCKFORD_ALPHABET, CardId, RandomIdGenerator
from mytrello.domain.errors import InvalidValueError
from mytrello.domain.settings import BoardSettings, LabelColor, parse_color
from mytrello.domain.timestamp import Timestamp


def test_generated_id_has_four_crockford_characters() -> None:
    card_id = RandomIdGenerator(random.Random(1)).new_id(set())

    assert len(card_id.value) == 4
    assert all(character in CROCKFORD_ALPHABET for character in card_id.value)


def test_generated_id_is_not_taken() -> None:
    first = RandomIdGenerator(random.Random(7)).new_id(set())

    second = RandomIdGenerator(random.Random(7)).new_id({first})

    assert second != first


@pytest.mark.parametrize("text", ["K7Q", "K7Q2X", "K7QI", "k7q2"])
def test_invalid_id_is_rejected(text: str) -> None:
    with pytest.raises(InvalidValueError):
        CardId(text)


def test_timestamp_has_minute_precision() -> None:
    assert Timestamp("2026-12-02 10:15").value == "2026-12-02 10:15"


def test_timestamp_with_seconds_is_rejected() -> None:
    with pytest.raises(InvalidValueError):
        Timestamp("2026-12-02 10:15:00")


def test_timestamps_order_chronologically() -> None:
    assert Timestamp("2026-12-02 09:59") < Timestamp("2026-12-02 10:00")


def test_undefined_label_is_gray() -> None:
    settings = BoardSettings(labels={"bug": LabelColor.RED})

    assert settings.color_of("bug") is LabelColor.RED
    assert settings.color_of("other") is LabelColor.GRAY


def test_color_outside_the_palette_is_rejected() -> None:
    with pytest.raises(InvalidValueError, match="unknown color 'pink'"):
        parse_color("pink")


def test_done_is_collapsed_by_default() -> None:
    assert BoardSettings().is_collapsed("Done")
    assert not BoardSettings().is_collapsed("Backlog")
