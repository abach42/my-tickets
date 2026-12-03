from pathlib import Path

from test_pilot_actions import MOVE, activity

from helpers import new_card, raw, run, run_as_ai, titles
from mytrello.core.board import Board
from ui_driver import running_ui


async def test_z_undoes_the_last_ai_write(board: Board, root: Path) -> None:
    card = new_card(board, "Fix login")
    async with running_ui(root) as ui:
        run_as_ai(board, MOVE, card=str(card.id), lane="In Progress")
        ui.session.watcher.poll()
        await ui.press()
        panel = ui.panel()
        await ui.press("z")
        line = activity(ui)

    assert "Undo last AI action" in panel
    assert titles(board, "Backlog") == ["Fix login"]
    assert line == "Undone: U1 · Move to lane… · T001 moved Backlog -> In Progress"


async def test_z_is_not_offered_without_ai_writes(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        panel = ui.panel()

    assert "Undo last AI action" not in panel


async def test_undo_asks_before_overwriting_a_human_change(
    board: Board, root: Path
) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))
    run(board, "Card: Add note", card=str(card.id), text="Mine.")
    changed = raw(card.path)
    async with running_ui(root) as ui:
        await ui.press("z")
        await ui.press("n")

    assert raw(card.path) == changed


async def test_undo_overwrites_a_human_change_when_confirmed(
    board: Board, root: Path
) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))
    run(board, "Card: Add note", card=str(card.id), text="Mine.")
    async with running_ui(root) as ui:
        await ui.press("z")
        await ui.press("y")

    assert not board.card("Fix login").is_urgent


async def test_undo_action_picks_an_older_write(board: Board, root: Path) -> None:
    card = new_card(board, "Fix login")
    other = new_card(board, "Write docs")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))
    run_as_ai(board, "Card: Mark urgent", card=str(other.id))
    async with running_ui(root) as ui:
        await ui.press("ctrl+p")
        await ui.type("undo choose")
        await ui.press("enter")
        await ui.type("t001")
        await ui.press("enter")

    assert not board.card("Fix login").is_urgent
    assert board.card("Write docs").is_urgent
