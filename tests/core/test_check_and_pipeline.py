from pathlib import Path

import pytest

from helpers import RecordingListener, RecordingReport, new_card, raw, run
from mytrello.core.board import Board
from mytrello.domain.actor import Actor


def messages(board: Board) -> list[str]:
    return [problem.message for problem in board.problems()]


def test_clean_board_has_no_problems(board: Board) -> None:
    new_card(board, "Task")

    assert board.problems() == []


def test_unparsable_card_is_reported_with_line_and_column(
    board: Board, root: Path
) -> None:
    (root / "Backlog" / "Broken.yaml").write_text("id: K7Q2\nrank: [1\n", "utf-8")

    problems = board.problems()

    assert len(problems) == 1
    assert problems[0].location.endswith("Broken.yaml:3:1")


def test_invalid_card_content_is_reported(board: Board, root: Path) -> None:
    (root / "Backlog" / "Bad.yaml").write_text("rank: high\n", "utf-8")

    assert messages(board) == ["rank must be an integer, found 'high'"]


def test_unparsable_board_file_is_reported(board: Board, root: Path) -> None:
    (root / ".board.yaml").write_text("lanes: [a\n", "utf-8")

    assert any(".board.yaml" in problem.location for problem in board.problems())


def test_nested_directory_in_a_lane_is_reported(board: Board, root: Path) -> None:
    (root / "Backlog" / "attachments").mkdir()

    assert messages(board) == ["directory inside a lane is ignored"]


def test_duplicate_titles_across_lanes_are_reported(board: Board, root: Path) -> None:
    new_card(board, "Task")
    (root / "Done" / "task.yaml").write_bytes(b"")

    assert messages(board) == ["duplicate title 'Task'", "duplicate title 'task'"]


def test_duplicate_ids_are_reported(board: Board, root: Path) -> None:
    card = new_card(board, "Task")
    (root / "Done" / "Copy.yaml").write_bytes(card.path.read_bytes())

    assert messages(board) == ["duplicate id 'T001'", "duplicate id 'T001'"]


def test_duplicate_id_is_fixed_on_the_newer_file(board: Board, root: Path) -> None:
    card = new_card(board, "Task")
    copy = root / "Done" / "Copy.yaml"
    copy.write_text(raw(card.path).replace("10:15", "11:00"), "utf-8")

    run(board, "Board: Fix duplicate ids", **{})

    assert (board.card("Task").id, board.problems()) == (card.id, [])


def test_undefined_label_is_reported(board: Board, root: Path) -> None:
    (root / "Backlog" / "Task.yaml").write_text("labels: [legacy]\n", "utf-8")

    assert messages(board) == ["label 'legacy' is not defined on the board"]


def test_check_command_shows_problems_in_the_report(
    board: Board, root: Path, report: RecordingReport
) -> None:
    (root / "Backlog" / "attachments").mkdir()

    run(board, "Board: Check")

    assert len(report.shown) == 1


def test_listeners_are_told_about_each_write(board: Board) -> None:
    listener = RecordingListener()
    board.subscribe(listener)

    new_card(board, "Task")

    event = listener.events[0]
    assert (event.actor, event.command, event.summary) == (
        Actor.HUMAN,
        "Card: New",
        "T001 created in Backlog",
    )


def test_failed_write_changes_nothing(board: Board, root: Path) -> None:
    before = sorted(path.name for path in (root / "Backlog").iterdir())

    with pytest.raises(Exception, match="not defined"):
        run(board, "Card: New", title="Task", lane="Backlog", labels=("ghost",))

    assert sorted(path.name for path in (root / "Backlog").iterdir()) == before
