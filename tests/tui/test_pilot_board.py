from pathlib import Path

import pytest

from helpers import new_card
from mytrello.core.board import Board
from mytrello.domain.lane import Autonomy
from mytrello.domain.settings import LabelColor
from mytrello.tui.overlays import ConfirmOverlay, MessageOverlay
from ui_driver import running_ui

CLEAR = "ctrl+u"
WATCH_SECONDS = 1.5


def lane_names(board: Board) -> list[str]:
    return [lane.name for lane in board.lanes()]


async def test_alt_n_creates_a_lane_before_pending(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+n")
        await ui.type("Review")
        await ui.press("enter")

    assert lane_names(board) == ["Backlog", "In Progress", "Review", "Pending", "Done"]


async def test_alt_r_renames_the_selected_lane(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+r", CLEAR)
        await ui.type("Ideas")
        await ui.press("enter")

    assert lane_names(board)[0] == "Ideas"


async def test_alt_right_moves_the_selected_lane(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+right")

    assert lane_names(board)[:2] == ["In Progress", "Backlog"]


async def test_alt_c_collapses_the_selected_lane(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+c")

    assert board.settings().is_collapsed("Backlog")


async def test_alt_x_deletes_an_empty_lane_after_confirmation(
    board: Board, root: Path
) -> None:
    async with running_ui(root) as ui:
        await ui.press("right", "alt+x", "y")

    assert "In Progress" not in lane_names(board)


async def test_alt_m_edits_the_lane_meaning_in_the_editor(
    board: Board, root: Path
) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+m")
        await ui.type("Ideas only")
        await ui.press("ctrl+s")

    assert board.lane("Backlog").meaning.strip() == "Ideas only"


async def test_esc_in_a_changed_editor_asks_before_discarding(
    board: Board, root: Path
) -> None:
    async with running_ui(root) as ui:
        await ui.press("b")
        await ui.type("Draft")
        await ui.press("escape")
        is_asking = isinstance(ui.screen, ConfirmOverlay)
        await ui.press("y")

    assert is_asking
    assert board.settings().description == ""


async def test_b_edits_the_board_description(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("b")
        await ui.type("My board")
        await ui.press("ctrl+s")

    assert board.settings().description.strip() == "My board"


async def test_w_sets_the_minimum_column_width(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("w", CLEAR)
        await ui.type("24")
        await ui.press("enter")

    assert board.settings().min_column_width == 24


async def test_g_defines_a_label_through_the_menu(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("g")
        await ui.type("define")
        await ui.press("enter")
        await ui.type("idea")
        await ui.press("enter")
        await ui.type("green")
        await ui.press("enter")

    assert board.settings().labels == {"idea": LabelColor.GREEN}


async def test_alt_a_sets_the_ai_autonomy_of_the_lane(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("alt+a")
        await ui.type("propose")
        await ui.press("enter")

    assert board.lane("Backlog").autonomy is Autonomy.PROPOSE


@pytest.mark.usefixtures("board")
async def test_k_shows_the_problems_of_the_board(root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("k")
        screen = ui.screen

    assert isinstance(screen, MessageOverlay)


async def test_the_board_reloads_when_a_file_changes_on_disk(
    board: Board, root: Path
) -> None:
    async with running_ui(root) as ui:
        new_card(board, "From outside")
        await ui.pilot.pause(WATCH_SECONDS)
        lines = ui.lines()

    assert "From outside" in lines[1]


@pytest.mark.usefixtures("board")
async def test_q_quits(root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("q")
        is_running = ui.app.is_running

    assert not is_running


@pytest.mark.usefixtures("board")
async def test_timer_hooks_run_when_the_tui_starts(root: Path) -> None:
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write("hooks:\n  every:\n    - {minutes: 15, run: flow sync}\n")
    async with running_ui(root) as ui:
        launched = ui.launcher.launched

    assert [launch.command for launch in launched] == ["flow sync"]
