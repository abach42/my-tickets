import pytest

from mytrello.core.catalog import build_registry
from mytrello.core.pipeline import Command
from mytrello.core.registry import (
    Arguments,
    CommandRegistry,
    CommandSpec,
    Screen,
    Surface,
)
from mytrello.domain.actor import Actor
from mytrello.domain.errors import InvalidValueError, NotFoundError
from mytrello.domain.lane import Autonomy

COMMANDS_OF_01_02_03 = (
    "Lane: New",
    "Lane: Rename",
    "Lane: Move left",
    "Lane: Move right",
    "Lane: Collapse / expand",
    "Lane: Delete",
    "Lane: Edit meaning",
    "Lane: Set AI autonomy…",
    "Board: Init",
    "Board: Check",
    "Board: Define label",
    "Board: Rename label",
    "Board: Recolor label",
    "Board: Delete label",
    "Card: New",
    "Card: Rename",
    "Card: Move to lane…",
    "Card: Move left",
    "Card: Move right",
    "Card: Move up",
    "Card: Move down",
    "Card: Move to top",
    "Card: Move to bottom",
    "Card: Mark done",
    "Card: Set pending",
    "Card: Add label",
    "Card: Remove label",
    "Card: Mark urgent",
    "Card: Clear urgent",
    "Card: Edit description",
    "Card: Add note",
    "Card: Ask AI",
    "Card: Close AI task",
    "Card: Reject AI task",
    "Card: Reopen AI task",
    "Card: Open file",
    "Card: Delete",
    "Card: Reply",
    "Card: Set AI task to question",
)
CLI_COMMANDS_OF_06 = {
    "new",
    "rename",
    "move",
    "rank",
    "label",
    "urgent",
    "desc",
    "note",
    "ask",
    "reply",
    "task-state",
    "lane-meaning",
    "init",
    "check",
}


def test_registry_lists_every_command_of_chapters_01_to_03() -> None:
    registry = build_registry()

    for name in COMMANDS_OF_01_02_03:
        assert registry.spec(name).name == name


def test_registry_covers_the_cli_write_commands_of_chapter_06() -> None:
    specs = build_registry().for_surface(Surface.CLI)

    assert {spec.cli.name for spec in specs if spec.cli} == CLI_COMMANDS_OF_06


def test_every_cli_command_has_a_binding() -> None:
    specs = build_registry().for_surface(Surface.CLI)

    assert all(spec.cli is not None for spec in specs)


def test_every_tui_command_is_on_a_screen() -> None:
    specs = build_registry().for_surface(Surface.TUI)

    assert all(spec.screens for spec in specs)


def test_deleting_is_tui_only_and_human_only() -> None:
    registry = build_registry()

    for name in ("Card: Delete", "Lane: Delete"):
        spec = registry.spec(name)
        assert (spec.surfaces, spec.actors) == ({Surface.TUI}, {Actor.HUMAN})


def test_ask_is_human_only_and_reply_is_ai_only() -> None:
    registry = build_registry()

    assert registry.spec("Card: Ask AI").actors == {Actor.HUMAN}
    assert registry.spec("Card: Reply").actors == {Actor.AI}


def test_shortcuts_of_the_board_view_match_the_spec() -> None:
    board = {
        spec.name: spec.shortcut for spec in build_registry().for_screen(Screen.BOARD)
    }

    assert (board["Card: New"], board["Card: Mark done"], board["Lane: New"]) == (
        "n",
        "d",
        "alt+n",
    )


def test_mark_done_has_german_aliases() -> None:
    assert "erledigt" in build_registry().spec("Card: Mark done").aliases


def test_command_names_are_looked_up_ignoring_case() -> None:
    assert build_registry().spec("card: new").name == "Card: New"


def test_unknown_command_is_reported() -> None:
    with pytest.raises(NotFoundError, match="unknown command"):
        build_registry().spec("Card: Fly")


def test_duplicate_shortcut_on_one_screen_is_rejected() -> None:
    spec = build_registry().spec("Card: New")
    twin = CommandSpec(
        "Card: Other", "x", spec.build, screens=spec.screens, shortcut="n"
    )

    with pytest.raises(InvalidValueError, match="duplicate board shortcut"):
        CommandRegistry((spec, twin))


def test_missing_required_argument_is_reported() -> None:
    with pytest.raises(InvalidValueError, match="missing argument 'card'"):
        Arguments({}).text("card")


def test_choice_outside_the_enum_is_reported() -> None:
    with pytest.raises(InvalidValueError, match="act, propose, none"):
        Arguments({"autonomy": "all"}).choice("autonomy", Autonomy)


def test_list_argument_accepts_comma_separated_text() -> None:
    assert Arguments({"lanes": "Backlog, In Progress"}).items("lanes") == (
        "Backlog",
        "In Progress",
    )


def test_built_commands_are_commands() -> None:
    command: Command = build_registry().spec("Board: Check").build(Arguments({}))

    assert hasattr(command, "execute")
