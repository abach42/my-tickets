from pathlib import Path

from helpers import new_card, titles
from mytrello.core.board import Board
from ui_driver import running_ui


async def restore(ui_keys: list[str], root: Path) -> None:
    async with running_ui(root) as ui:
        await ui.press("x", "y")
        await ui.press("ctrl+p")
        await ui.type("restore deleted")
        await ui.press("enter")
        for key in ui_keys:
            await ui.press(key)


async def test_a_deleted_card_can_be_restored(board: Board, root: Path) -> None:
    new_card(board, "Fix login")

    await restore(["enter"], root)

    assert titles(board, "Backlog") == ["Fix login"]


async def test_the_restored_card_is_selected(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    new_card(board, "Write docs")
    async with running_ui(root) as ui:
        await ui.press("down", "x", "y")
        await ui.press("ctrl+p")
        await ui.type("restore deleted")
        await ui.press("enter", "enter")
        status = ui.status()

    assert titles(board, "Backlog") == ["Fix login", "Write docs"]
    assert "Write docs" in status


async def test_cancelling_the_picker_restores_nothing(board: Board, root: Path) -> None:
    new_card(board, "Fix login")

    await restore(["escape"], root)

    assert titles(board, "Backlog") == []
