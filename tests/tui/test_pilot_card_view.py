from pathlib import Path

from helpers import new_card, run, run_as_ai, titles
from mytrello.core.board import Board
from mytrello.domain.worklog import EntryType, TaskState
from mytrello.tui.board_screen import BoardScreen
from mytrello.tui.card_screen import CardScreen
from mytrello.tui.editor import CommentEditorOverlay
from ui_driver import running_ui

PANEL_ROWS = [
    "? Comment to AI s AI comment state… c Comment",
    "e Edit description r Rename card m Move to lane…",
    "d Mark done p Set pending Shift+←→ Move card to next lane",
    "u Urgent on / off l Labels… x Delete card",
    "f Open file ↑↓ PgUp/Dn Scroll Home/End Top / bottom",
    "Ctrl+P Command line Esc Back to board",
]


def asked(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Find the cause.")


async def test_the_card_view_shows_header_description_and_worklog(
    labelled: Board, root: Path
) -> None:
    run(labelled, "Card: New", title="Task", lane="Backlog", labels=("bug",))
    run(labelled, "Card: Edit description", card="Task", text="Users log out.")
    run(labelled, "Card: Add note", card="Task", text="Reproduced.")
    async with running_ui(root) as ui:
        await ui.press("enter")
        page = ui.page()

    assert page[0].startswith(" Task ")
    assert page[0].rstrip().endswith("T001 · Backlog")
    assert page[1] == " bug"
    assert " Users log out." in [line.rstrip() for line in page]
    assert any(line.startswith("┌ #1 · 2026-12-02 10:15 · Comment") for line in page)


async def test_the_panel_lists_the_card_commands_like_the_spec(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter")
        panel = ui.card_panel().splitlines()

    assert panel[0].startswith("─ Commands ─")
    assert [" ".join(row.split()) for row in panel[1:]] == PANEL_ROWS


async def test_c_adds_a_comment(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "c")
        await ui.type("Looked at it")
        await ui.press("ctrl+enter")
        page = ui.page()

    entry = board.card("Task").worklog.entries[0]
    assert (entry.type, entry.text) == (EntryType.NOTE, "Looked at it")
    assert "│ Looked at it" in "\n".join(page)


async def test_question_mark_comments_to_the_ai_and_links_to_its_last_answer(
    board: Board, root: Path
) -> None:
    asked(board)
    run_as_ai(board, "Card: Reply", card="Task", no="1", text="Which?", outcome="ask")
    async with running_ui(root) as ui:
        await ui.press("enter", "question_mark")
        await ui.type("The first one")
        await ui.press("ctrl+enter")

    entries = board.card("Task").worklog.entries
    assert (entries[2].type, entries[2].state, entries[2].re) == (
        EntryType.AI_TASK,
        TaskState.OPEN,
        2,
    )
    assert entries[0].state is TaskState.DONE


async def test_s_sets_the_state_of_the_picked_ai_task(board: Board, root: Path) -> None:
    asked(board)
    async with running_ui(root) as ui:
        await ui.press("enter", "s", "enter")
        await ui.type("rejected")
        await ui.press("enter")

    assert board.card("Task").worklog.entries[0].state is TaskState.REJECTED


async def test_s_without_ai_tasks_changes_nothing(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "s")
        screen = ui.screen

    assert isinstance(screen, CardScreen)


async def test_the_command_line_closes_an_ai_task(board: Board, root: Path) -> None:
    asked(board)
    async with running_ui(root) as ui:
        await ui.press("enter", "ctrl+p")
        await ui.type("close ai")
        await ui.press("enter", "enter")

    assert board.card("Task").worklog.entries[0].state is TaskState.DONE


async def test_e_edits_the_description(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "e")
        await ui.type("New text")
        await ui.press("ctrl+s")
        page = ui.page()

    assert board.card("Task").description == "New text"
    assert " New text" in [line.rstrip() for line in page]


async def test_d_moves_the_open_card_to_done_and_keeps_it_open(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "d")
        header = ui.page()[0]

    assert titles(board, "Done") == ["Task"]
    assert header.rstrip().endswith("· Done")


async def test_x_deletes_the_card_and_returns_to_the_board(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "x", "y")
        screen = ui.screen

    assert titles(board, "Backlog") == []
    assert isinstance(screen, BoardScreen)


async def test_f_opens_the_card_file(board: Board, root: Path) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter", "f")
        opened = ui.opener.opened

    assert [path.name for path in opened] == ["Task.yaml"]


async def test_the_card_view_opens_at_the_end_of_a_long_worklog(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    for no in range(1, 13):
        run(board, "Card: Add note", card="Task", text=f"Note {no}.")
    async with running_ui(root) as ui:
        await ui.press("enter")
        end = ui.page()
        await ui.press("home")
        top = ui.page()

    assert any("Note 12." in line for line in end)
    assert top[0].startswith(" Task ")


async def test_the_card_view_opens_at_the_question_for_the_human(
    board: Board, root: Path
) -> None:
    asked(board)
    run_as_ai(board, "Card: Reply", card="Task", no="1", text="Which?", outcome="ask")
    for no in range(1, 13):
        run(board, "Card: Add note", card="Task", text=f"Note {no}.")
    async with running_ui(root) as ui:
        await ui.press("enter")
        first = ui.page()[0]

    assert first.startswith("╔ #2 ") and "waiting for you" in first


async def test_the_card_view_redraws_when_the_file_changes(
    board: Board, root: Path
) -> None:
    new_card(board, "Task")
    async with running_ui(root) as ui:
        await ui.press("enter")
        run(board, "Card: Add note", card="Task", text="From outside.")
        ui.session.watcher.poll()
        await ui.press()
        page = "\n".join(ui.page())

    assert "From outside." in page


async def test_the_opened_card_is_drawn_on_the_terminal(
    board: Board, root: Path
) -> None:
    run(board, "Card: New", title="Fix login", lane="Backlog", description="Steps")
    async with running_ui(root) as ui:
        await ui.press("enter")
        await ui.pilot.pause(0.2)
        drawn = ui.drawn()

    assert "Fix login" in drawn
    assert "Steps" in drawn


async def test_a_comment_is_written_in_a_small_editor_below_the_worklog(
    board: Board, root: Path
) -> None:
    asked(board)
    run_as_ai(
        board, "Card: Reply", card="Task", no="1", text="Cause is in X.", outcome="ask"
    )
    async with running_ui(root) as ui:
        await ui.press("enter", "question_mark")
        await ui.type("Thanks")
        is_small_editor = isinstance(ui.screen, CommentEditorOverlay)
        drawn = ui.drawn()

    assert is_small_editor
    assert "Cause is in X." in drawn
    assert "Thanks" in drawn
