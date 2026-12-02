from pathlib import Path

import pytest

from mt_runner import Mt
from mytrello.cli.parser import hoist_global_options
from mytrello.cli.session import resolve_actor
from mytrello.domain.actor import Actor
from mytrello.domain.errors import InvalidValueError


def test_the_board_is_found_in_a_parent_directory(mt: Mt, root: Path) -> None:
    mt.cwd = root / "Backlog"

    assert mt.ok("board")[0] == "# Backlog"


def test_the_board_option_wins_over_the_environment(mt: Mt, root: Path) -> None:
    mt.cwd = root.parent
    mt.environment["MT_BOARD"] = str(root.parent)

    assert mt.ok("--board", str(root), "board")[0] == "# Backlog"


def test_the_board_comes_from_the_environment(mt: Mt, root: Path) -> None:
    mt.cwd = root.parent
    mt.environment["MT_BOARD"] = str(root)

    assert mt.ok("board")[0] == "# Backlog"


def test_without_a_board_the_command_fails(mt: Mt, tmp_path: Path) -> None:
    mt.cwd = tmp_path

    result = mt("board")

    assert result.code == 1
    assert result.err.startswith("ERR: no .board.yaml found in")


def test_a_usage_error_is_one_err_line(mt: Mt) -> None:
    result = mt("move", "T001")

    assert (result.code, result.out) == (1, "")
    assert result.err == "ERR: mt move: the following arguments are required: lane\n"


def test_an_unknown_command_is_a_usage_error(mt: Mt) -> None:
    result = mt("delete", "T001")

    assert result.err.startswith("ERR: mt: argument command: invalid choice")


def test_an_unknown_card_fails(mt: Mt) -> None:
    result = mt("note", "ZZZZ", "text")

    assert result.err == "ERR: card 'ZZZZ' not found\n"


def test_the_human_is_the_default_actor() -> None:
    assert resolve_actor(is_ai=False, environment={}) is Actor.HUMAN


def test_mt_actor_ai_makes_the_ai_the_actor() -> None:
    assert resolve_actor(is_ai=False, environment={"MT_ACTOR": "AI"}) is Actor.AI


def test_the_ai_option_makes_the_ai_the_actor() -> None:
    assert resolve_actor(is_ai=True, environment={"MT_ACTOR": "human"}) is Actor.AI


def test_an_unknown_mt_actor_is_refused() -> None:
    with pytest.raises(InvalidValueError, match="MT_ACTOR must be human or ai"):
        resolve_actor(is_ai=False, environment={"MT_ACTOR": "robot"})


def test_global_options_are_moved_in_front() -> None:
    argv = ["label", "K7Q2", "-bug", "--ai", "--board", "x", "+review"]

    hoisted = hoist_global_options(argv)

    assert hoisted == ["--ai", "--board", "x", "label", "K7Q2", "-bug", "+review"]


def test_the_board_option_with_equals_sign_is_moved_in_front() -> None:
    assert hoist_global_options(["board", "--board=x"]) == ["--board=x", "board"]
