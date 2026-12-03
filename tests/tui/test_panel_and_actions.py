from pathlib import Path

from helpers import RecordingReport
from mytrello.core.catalog import build_registry
from mytrello.core.registry import Screen, Surface
from mytrello.tui.board_actions import PAIRS, board_actions
from mytrello.tui.collectors import board_collectors
from mytrello.tui.panel import panel_columns, panel_entries, render_panel
from mytrello.wiring import Ports, trash_store

ACTIONS = board_actions(
    build_registry(),
    board_collectors(),
    trash_store(Path("unused"), Ports(report=RecordingReport())),
)


def test_the_panel_has_three_columns_at_110() -> None:
    assert panel_columns(110) == 3


def test_the_panel_has_one_column_on_a_narrow_screen() -> None:
    assert panel_columns(40) == 1


def test_every_board_command_of_the_registry_is_in_the_command_line() -> None:
    specs = build_registry().for_screen(Screen.BOARD)
    expected = {spec.name for spec in specs if Surface.TUI in spec.surfaces}

    assert expected <= {action.info.name for action in ACTIONS}


def test_every_shortcut_of_the_board_view_is_unique() -> None:
    shortcuts = [action.info.shortcut for action in ACTIONS if action.info.shortcut]

    assert len(shortcuts) == len(set(shortcuts))


def test_paired_moves_share_one_panel_entry() -> None:
    entries = panel_entries(ACTIONS, PAIRS)

    assert ("Shift+←→", "Move card to next lane") in [
        (entry.keys, entry.title) for entry in entries
    ]


def test_the_panel_starts_like_the_board_view_of_the_spec() -> None:
    lines = render_panel(panel_entries(ACTIONS, PAIRS), 110)

    assert lines[1].plain.split() == [
        *("Enter", "Open", "card"),
        *("m", "Move", "to", "lane…"),
        *("Shift+←→", "Move", "card", "to", "next", "lane"),
    ]


def test_composites_are_offered_with_their_shortcuts() -> None:
    titles = {action.info.shortcut: action.info.title for action in ACTIONS}

    assert (titles["l"], titles["u"], titles["g"]) == (
        "Labels…",
        "Urgent on / off",
        "Edit labels (board)",
    )
