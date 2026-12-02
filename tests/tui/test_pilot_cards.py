from pathlib import Path

from helpers import new_card, run, titles
from mytrello.core.board import Board
from mytrello.tui.board_screen import BoardScreen
from mytrello.tui.card_screen import CardScreen
from mytrello.tui.overlays import ConfirmOverlay
from ui_driver import running_ui

CLEAR = "ctrl+u"


async def test_the_board_view_fills_110_columns_like_the_spec(
    labelled: Board, root: Path
) -> None:
    run(labelled, "Lane: New", name="Review")
    run(labelled, "Card: New", title="Fix login timeout", lane="Backlog", urgent=True)
    async with running_ui(root) as ui:
        lines = ui.lines()

    assert {len(line) for line in lines} == {110}
    assert lines[0].startswith("┌ Backlog (1) ─────────────┬ In Progress (0) ───")
    assert lines[1].startswith("│▶! Fix login timeout      │")


async def test_the_status_line_describes_the_selected_card(
    labelled: Board, root: Path
) -> None:
    run(labelled, "Card: New", title="Fix it", lane="Backlog", labels=("bug",))
    async with running_ui(root) as ui:
        status = ui.status()

    assert status == " T001 · Fix it · Backlog · bug"


async def test_n_creates_a_card_in_the_selected_lane(board: Board, root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("right", "n")
        await ui.type("Write notes")
        await ui.press("enter")

    assert titles(board, "In Progress") == ["Write notes"]


async def test_r_renames_the_card_starting_from_its_title(
    board: Board, root: Path
) -> None:
    new_card(board, "Old title")
    async with running_ui(root) as ui:
        await ui.press("r", "space")
        await ui.type("plus")
        await ui.press("enter")

    assert titles(board, "Backlog") == ["Old title plus"]


async def test_an_invalid_title_is_refused_and_the_card_stays(
    board: Board, root: Path
) -> None:
    new_card(board, "Old title")
    async with running_ui(root) as ui:
        await ui.press("r", CLEAR)
        await ui.type("bad_title")
        await ui.press("enter")
        screen = ui.screen

    assert titles(board, "Backlog") == ["Old title"]
    assert isinstance(screen, BoardScreen)


async def test_m_moves_the_card_to_the_picked_lane(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("m")
        await ui.type("progress")
        await ui.press("enter")
        status = ui.status()

    assert titles(board, "In Progress") == ["Task"]
    assert "In Progress" in status


async def test_shift_right_moves_the_card_and_the_selection_follows(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("shift+right", "shift+right")

    assert titles(board, "Pending") == ["Task"]


async def test_shift_down_moves_the_card_down(board: Board, root: Path) -> None:
    new_card(board, "One")
    new_card(board, "Two")
    async with running_ui(root) as ui:
        await ui.press("shift+down")

    assert titles(board, "Backlog") == ["Two", "One"]


async def test_d_marks_the_card_done(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("d")

    assert titles(board, "Done") == ["Task"]


async def test_u_toggles_urgent(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("u")
        is_urgent = ui.board.card("Task").is_urgent
        await ui.press("u")

    assert is_urgent
    assert not board.card("Task").is_urgent


async def test_l_toggles_the_picked_label(labelled: Board, root: Path) -> None:
    new_card(labelled, "Task")
    async with running_ui(root) as ui:
        await ui.press("l")
        await ui.type("review")
        await ui.press("enter")

    assert labelled.card("Task").labels == ("review",)


async def test_x_deletes_the_card_after_confirmation(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("x")
        is_asking = isinstance(ui.screen, ConfirmOverlay)
        await ui.press("y")

    assert is_asking
    assert titles(board, "Backlog") == []


async def test_x_keeps_the_card_when_the_human_says_no(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("x", "n")

    assert titles(board, "Backlog") == ["Task"]


async def test_enter_opens_the_card_view_and_esc_returns(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter")
        opened = ui.screen
        await ui.press("escape")
        back = ui.screen

    assert isinstance(opened, CardScreen)
    assert isinstance(back, BoardScreen)


async def test_t_opens_a_card_with_an_open_ai_task(board: Board, root: Path) -> None:
    new_card(board, "Quiet")
    new_card(board, "Asked")
    run(board, "Card: Ask AI", card="Asked", text="Please check.")
    async with running_ui(root) as ui:
        await ui.press("t", "enter")
        screen = ui.screen

    assert isinstance(screen, CardScreen)


async def test_search_selects_the_picked_card(board: Board, root: Path) -> None:
    new_card(board, "One")
    new_card(board, "Busy", "In Progress")
    async with running_ui(root) as ui:
        await ui.press("slash")
        await ui.type("busy")
        await ui.press("enter")
        status = ui.status()

    assert "Busy" in status


async def test_f_filters_by_label_and_esc_clears_the_filter(
    labelled: Board, root: Path
) -> None:
    new_card(labelled, "Plain")
    run(labelled, "Card: New", title="Broken", lane="Backlog", labels=("bug",))
    async with running_ui(root) as ui:
        await ui.press("f")
        await ui.type("bug")
        await ui.press("enter")
        filtered = ui.lines()[0]
        await ui.press("escape")
        cleared = ui.lines()[0]

    assert filtered.startswith("┌ Backlog (1)")
    assert cleared.startswith("┌ Backlog (2)")


async def test_the_command_line_runs_the_picked_command(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("ctrl+p")
        await ui.type("mark done")
        await ui.press("enter")

    assert titles(board, "Done") == ["Task"]
