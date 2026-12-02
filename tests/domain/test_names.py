import re

import pytest

from mytrello.domain.errors import InvalidNameError
from mytrello.domain.names import (
    Title,
    from_file_stem,
    is_card_file_name,
    is_hidden,
    to_file_stem,
    validate_label_name,
    validate_lane_name,
)


def test_title_maps_spaces_to_underscores_in_the_file_name() -> None:
    assert Title("Fix login timeout").file_name == "Fix_login_timeout.yaml"


def test_file_name_maps_underscores_back_to_spaces() -> None:
    assert Title.from_file_name("Fix_login_timeout.yaml").text == "Fix login timeout"


def test_lane_directory_follows_the_same_mapping() -> None:
    assert to_file_stem("In Progress") == "In_Progress"
    assert from_file_stem("In_Progress") == "In Progress"


@pytest.mark.parametrize(
    "character", ["_", "\\", "/", ":", "*", "?", '"', "<", ">", "|"]
)
def test_forbidden_character_is_rejected_and_named(character: str) -> None:
    expected = re.escape(f"invalid character {character!r}")
    with pytest.raises(InvalidNameError, match=expected):
        Title(f"a{character}b")


def test_control_character_is_rejected_and_named() -> None:
    with pytest.raises(InvalidNameError, match="U\\+0009"):
        Title("a\tb")


@pytest.mark.parametrize("text", [" leading", "trailing "])
def test_surrounding_spaces_are_rejected(text: str) -> None:
    with pytest.raises(InvalidNameError, match="start or end with a space"):
        Title(text)


def test_trailing_dot_is_rejected() -> None:
    with pytest.raises(InvalidNameError, match="end with '.'"):
        Title("Version 2.")


@pytest.mark.parametrize(
    "text", ["CON", "prn", "Aux", "NUL", "COM1", "lpt9", "con.txt"]
)
def test_reserved_windows_name_is_rejected(text: str) -> None:
    with pytest.raises(InvalidNameError, match="reserved Windows name"):
        Title(text)


def test_name_like_a_reserved_name_is_accepted() -> None:
    assert Title("Console").text == "Console"


def test_empty_title_is_rejected() -> None:
    with pytest.raises(InvalidNameError, match="1-120 characters"):
        Title("")


def test_title_of_120_characters_is_accepted() -> None:
    assert len(Title("x" * 120).text) == 120


def test_title_of_121_characters_is_rejected() -> None:
    with pytest.raises(InvalidNameError, match="1-120 characters"):
        Title("x" * 121)


def test_lane_name_follows_the_title_rules() -> None:
    with pytest.raises(InvalidNameError, match="lane name"):
        validate_lane_name("In_Progress")


def test_label_name_must_not_contain_spaces() -> None:
    with pytest.raises(InvalidNameError, match="must not contain spaces"):
        validate_label_name("needs review")


def test_label_name_with_dash_is_accepted() -> None:
    validate_label_name("needs-review")


def test_dot_names_are_hidden() -> None:
    assert is_hidden(".board.yaml")
    assert is_hidden(".git")
    assert not is_hidden("Backlog")


def test_only_visible_yaml_files_are_cards() -> None:
    assert is_card_file_name("Fix_login.yaml")
    assert not is_card_file_name(".lane.yaml")
    assert not is_card_file_name("notes.txt")
    assert not is_card_file_name(".yaml")
