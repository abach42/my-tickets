import pytest

from helpers import new_card, run, run_as_ai
from mytrello.core.board import Board
from mytrello.domain.actor import Actor
from mytrello.domain.errors import InvalidValueError, NotAllowedError
from mytrello.domain.worklog import EntryType, TaskState


def test_note_is_appended_with_the_acting_actor(board: Board) -> None:
    new_card(board, "Task")

    run_as_ai(board, "Card: Add note", card="Task", text="Did it.")

    entry = board.card("Task").worklog.entry(1)
    assert (entry.type, entry.by, entry.text) == (EntryType.NOTE, Actor.AI, "Did it.")


def test_empty_note_is_rejected(board: Board) -> None:
    new_card(board, "Task")

    with pytest.raises(InvalidValueError, match="note must not be empty"):
        run(board, "Card: Add note", card="Task", text="  ")


def test_ask_ai_creates_an_open_task(board: Board) -> None:
    new_card(board, "Task")

    run(board, "Card: Ask AI", card="Task", text="Find the bug.")

    entry = board.card("Task").worklog.entry(1)
    assert (entry.type, entry.state, entry.re) == (
        EntryType.AI_TASK,
        TaskState.OPEN,
        None,
    )


def test_reply_answers_the_task_and_sets_its_state(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Find the bug.")

    run_as_ai(board, "Card: Reply", card="Task", no="1", text="Found.", outcome="close")

    worklog = board.card("Task").worklog
    assert worklog.entry(1).state is TaskState.DONE
    assert (worklog.entry(2).type, worklog.entry(2).re) == (EntryType.REPLY, 1)


def test_ask_after_a_question_links_and_closes_it(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Fix it.")
    run_as_ai(board, "Card: Reply", card="Task", no="1", text="Which?", outcome="ask")

    run(board, "Card: Ask AI", card="Task", text="The first.")

    worklog = board.card("Task").worklog
    assert worklog.entry(1).state is TaskState.DONE
    assert (worklog.entry(3).re, worklog.entry(3).state) == (2, TaskState.OPEN)


def test_question_is_counted_for_the_board(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Fix it.")
    run_as_ai(board, "Card: Reply", card="Task", no="1", text="Which?", outcome="ask")

    card = board.card("Task")

    assert (card.open_tasks, card.questions) == (0, 1)


def test_reply_to_a_note_is_rejected(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Add note", card="Task", text="Just a note.")

    with pytest.raises(NotAllowedError, match="not an AI task"):
        run_as_ai(board, "Card: Reply", card="Task", no="1", text="x", outcome="close")


def test_task_state_can_be_reopened(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Fix it.")
    run(board, "Card: Reject AI task", card="Task", no="1")

    run(board, "Card: Reopen AI task", card="Task", no="1")

    assert board.card("Task").worklog.entry(1).state is TaskState.OPEN


def test_existing_entries_are_not_rewritten(board: Board) -> None:
    card = new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Fix it.")
    before = card.path.read_text(encoding="utf-8")

    run(board, "Card: Add note", card="Task", text="More.")

    after = card.path.read_text(encoding="utf-8")
    assert after.split("worklog:")[1].startswith(before.split("worklog:")[1])


def test_ask_ai_is_human_only(board: Board) -> None:
    new_card(board, "Task")

    with pytest.raises(NotAllowedError, match="not allowed for actor ai"):
        run_as_ai(board, "Card: Ask AI", card="Task", text="x")


def test_reply_is_ai_only(board: Board) -> None:
    new_card(board, "Task")
    run(board, "Card: Ask AI", card="Task", text="Fix it.")

    with pytest.raises(NotAllowedError, match="not allowed for actor human"):
        run(board, "Card: Reply", card="Task", no="1", text="x", outcome="close")


def test_delete_is_human_only(board: Board) -> None:
    new_card(board, "Task")

    with pytest.raises(NotAllowedError):
        run_as_ai(board, "Card: Delete", card="Task")
