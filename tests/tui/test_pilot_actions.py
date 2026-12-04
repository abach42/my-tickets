from pathlib import Path

from helpers import START, new_card, run, titles
from mytrello.core.board import Board
from mytrello.core.registry import ArgumentValue
from mytrello.domain.worklog import EntryType
from mytrello.session.action import ActionState
from mytrello.session.proposal import ProposedCommand
from ui_driver import Ui, activity, running_ui

MOVE = "Card: Move to lane…"
AFTER_DELAY = 0.5


async def act(ui: Ui, name: str, **values: ArgumentValue) -> None:
    """`mt act`: the AI queues a command; the TUI notices on its next poll."""
    ui.session.bridge.queue.enqueue([ProposedCommand(name, values)], START)
    ui.session.watcher.poll()
    ui.app.player.tick()
    await ui.press()


async def play(ui: Ui) -> None:
    """Let the 400 ms pass and the player run the staged action."""
    ui.stopwatch.advance(AFTER_DELAY)
    ui.app.player.tick()
    await ui.press()


def action_states(ui: Ui) -> list[str]:
    return [str(action.state) for action in ui.session.bridge.queue.actions()]


async def test_an_action_first_moves_the_ai_cursor_to_its_card(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    new_card(board, "Write docs")
    async with running_ui(root) as ui:
        await act(ui, MOVE, card="T002", lane="In Progress")
        lines = ui.lines()
        states = action_states(ui)

    assert any("◆  Write docs" in line for line in lines)
    assert states == ["queued"]
    assert titles(board, "In Progress") == []


async def test_the_action_runs_after_the_delay_and_is_announced(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await act(ui, MOVE, card="T001", lane="In Progress")
        await play(ui)
        line = activity(ui)
        states = action_states(ui)

    assert titles(board, "In Progress") == ["Fix login"]
    assert states == ["done"]
    assert line == "AI ◆ Move to lane… · T001 moved Backlog -> In Progress · z undo"


async def test_a_failing_action_is_recorded_as_failed(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    run(board, "Lane: Set AI autonomy…", lane="Backlog", autonomy="propose")
    async with running_ui(root) as ui:
        await act(ui, "Card: Mark urgent", card="T001")
        await play(ui)
        action = ui.session.bridge.queue.action("A1")
        line = activity(ui)

    assert action.state is ActionState.FAILED
    assert "allows proposals only" in action.error
    assert line.startswith("AI ◆ Mark urgent failed:")


async def test_a_human_key_cancels_the_queue_and_pauses_the_ai(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await act(ui, "Card: Mark urgent", card="T001")
        await ui.press("down")
        await play(ui)
        states = action_states(ui)
        is_paused = ui.session.bridge.is_paused()
        line = activity(ui)

    assert states == ["cancelled"]
    assert is_paused
    assert line == "AI paused · AI: Resume or ? to continue"
    assert not board.card("Fix login").is_urgent


async def test_actions_wait_while_an_input_is_open(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.press("n")
        await act(ui, "Card: Mark urgent", card="T001")
        await play(ui)
        states = action_states(ui)

    assert states == ["queued"]


async def test_resume_ends_the_pause(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.pause()
        await ui.press("ctrl+p")
        await ui.type("resume")
        await ui.press("enter")
        is_paused = ui.session.bridge.is_paused()

    assert not is_paused


async def test_question_mark_on_the_board_comments_to_the_ai_on_the_selected_card(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write("hooks:\n  ask:\n    - run: ask-claude\n")
    async with running_ui(root) as ui:
        await ui.press("question_mark")
        await ui.type("Why does it fail")
        await ui.press("ctrl+enter")
        [launch] = ui.launcher.launched

    [entry] = board.card("Fix login").worklog.entries
    assert (entry.type, entry.text) == (EntryType.AI_TASK, "Why does it fail")
    assert launch.environment["MT_ENTRY_NO"] == "1"


async def test_a_comment_to_the_ai_ends_the_pause(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.pause()
        await ui.press("question_mark")
        await ui.type("Go on")
        await ui.press("ctrl+j")
        is_paused = ui.session.bridge.is_paused()

    assert not is_paused


async def test_a_message_of_the_ai_shows_in_the_activity_line(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.messages.say("3 proposals for Backlog ready.", START)
        ui.session.watcher.poll()
        await ui.press()
        line = activity(ui)

    assert line == "AI: 3 proposals for Backlog ready."


async def test_esc_clears_the_activity_line_first(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.messages.say("Hello.", START)
        ui.session.watcher.poll()
        await ui.press()
        await ui.press("escape")
        line = activity(ui)

    assert line == ""


async def test_the_activity_line_is_part_of_the_screen_file(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.messages.say("Hello.", START)
        ui.session.watcher.poll()
        await ui.press()
        text = ui.board_screen().screen_text()

    assert "\n AI: Hello.\n" in text


async def test_the_ai_cursor_is_in_the_screen_header_and_fades(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await act(ui, "Card: Mark urgent", card="T001")
        now = ui.board_screen().screen_text()
        ui.stopwatch.advance(31)
        later = ui.board_screen().screen_text()

    assert "ai_cursor: T001" in now
    assert "ai_cursor: none" in later


async def test_a_new_proposal_moves_the_ai_cursor(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    new_card(board, "Write docs")
    async with running_ui(root) as ui:
        ui.session.bridge.propose(
            [ProposedCommand(MOVE, {"card": "T002", "lane": "Done"})], "r", START
        )
        ui.session.watcher.poll()
        await ui.press()
        lines = ui.lines()

    assert any("◆  Write docs" in line for line in lines)


async def test_a_long_message_also_opens_an_overlay(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        ui.session.bridge.messages.say("Two cards wait.\nBoth in Review.", START)
        ui.session.watcher.poll()
        await ui.press()
        overlay = ui.screen
        line = activity(ui.app.screen_stack[-2])

    assert overlay is not ui.board_screen
    assert line == "AI: Two cards wait. …"


async def test_the_card_view_shows_the_activity_line_and_interrupts(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.press("enter")
        await act(ui, "Card: Mark urgent", card="T001")
        await ui.press("down")
        line = activity(ui.card_screen())
        states = action_states(ui)

    assert states == ["cancelled"]
    assert line == "AI paused · AI: Resume or ? to continue"
