import pytest

from mytrello.tui.fuzzy import fuzzy_filter
from mytrello.tui.keys import display_key, display_pair


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        ("n", "n"),
        ("shift+left", "Shift+←"),
        ("shift+home", "Shift+Home"),
        ("alt+n", "Alt+n"),
        ("ctrl+p", "Ctrl+P"),
        ("f5", "F5"),
        ("escape", "Esc"),
        ("slash", "/"),
    ],
)
def test_keys_are_shown_as_in_the_command_panel(key: str, shown: str) -> None:
    assert display_key(key) == shown


def test_a_key_pair_shares_its_modifier() -> None:
    assert display_pair("shift+left", "shift+right") == "Shift+←→"


NAMES = ["Card: Move to lane…", "Card: Mark done", "Lane: New"]


def test_fuzzy_filter_keeps_items_containing_every_word() -> None:
    assert fuzzy_filter("card move", NAMES, str) == ["Card: Move to lane…"]


def test_fuzzy_filter_accepts_scattered_letters() -> None:
    assert fuzzy_filter("mvln", NAMES, str) == ["Card: Move to lane…"]


def test_direct_hits_come_before_scattered_ones() -> None:
    assert fuzzy_filter("lane", NAMES, str) == ["Card: Move to lane…", "Lane: New"]


def test_an_empty_query_keeps_everything_in_order() -> None:
    assert fuzzy_filter("", NAMES, str) == NAMES
