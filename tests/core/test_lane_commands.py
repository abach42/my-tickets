from pathlib import Path

import pytest

from helpers import new_card, raw, run
from mytrello.core.board import Board
from mytrello.domain.errors import AlreadyExistsError, NotAllowedError
from mytrello.domain.lane import Autonomy


def lane_names(board: Board) -> list[str]:
    return [lane.name for lane in board.lanes()]


def test_new_lane_is_placed_before_the_fixed_lanes(board: Board, root: Path) -> None:
    run(board, "Lane: New", name="Review", text="Cards waiting for review.")

    assert lane_names(board) == ["Backlog", "In Progress", "Review", "Pending", "Done"]
    assert board.lane("Review").meaning == "Cards waiting for review."
    assert (root / "Review" / ".lane.yaml").is_file()


def test_lane_names_are_unique_ignoring_case(board: Board) -> None:
    with pytest.raises(AlreadyExistsError):
        run(board, "Lane: New", name="backlog")


def test_fixed_lane_name_cannot_be_taken(board: Board) -> None:
    with pytest.raises(AlreadyExistsError):
        run(board, "Lane: New", name="Done")


def test_rename_renames_directory_and_order_entry(board: Board, root: Path) -> None:
    card = new_card(board, "Task", lane="In Progress")

    run(board, "Lane: Rename", lane="In Progress", name="Doing")

    assert lane_names(board) == ["Backlog", "Doing", "Pending", "Done"]
    assert board.card(str(card.id)).lane == "Doing"
    assert (root / "Doing" / "Task.yaml").is_file()


def test_fixed_lane_cannot_be_renamed(board: Board) -> None:
    with pytest.raises(NotAllowedError, match="fixed lane"):
        run(board, "Lane: Rename", lane="Pending", name="Waiting")


def test_move_lane_right_swaps_with_the_neighbour(board: Board, root: Path) -> None:
    run(board, "Lane: Move right", lane="Backlog")

    assert lane_names(board) == ["In Progress", "Backlog", "Pending", "Done"]
    assert raw(root / ".board.yaml") == "lanes: [In Progress, Backlog]\n"


def test_lane_cannot_move_past_the_fixed_lanes(board: Board) -> None:
    with pytest.raises(NotAllowedError, match="cannot move further right"):
        run(board, "Lane: Move right", lane="In Progress")


def test_fixed_lane_cannot_be_moved(board: Board) -> None:
    with pytest.raises(NotAllowedError, match="fixed lane"):
        run(board, "Lane: Move left", lane="Done")


def test_collapse_toggles_the_lane(board: Board) -> None:
    run(board, "Lane: Collapse / expand", lane="Backlog")
    collapsed = board.settings().is_collapsed("Backlog")

    run(board, "Lane: Collapse / expand", lane="Backlog")

    assert (collapsed, board.settings().is_collapsed("Backlog")) == (True, False)


def test_done_can_be_expanded(board: Board) -> None:
    run(board, "Lane: Collapse / expand", lane="Done")

    assert not board.settings().is_collapsed("Done")


def test_delete_removes_an_empty_lane(board: Board, root: Path) -> None:
    run(board, "Lane: Delete", lane="In Progress")

    assert lane_names(board) == ["Backlog", "Pending", "Done"]
    assert not (root / "In_Progress").exists()


def test_lane_with_cards_cannot_be_deleted(board: Board) -> None:
    new_card(board, "Task", lane="In Progress")

    with pytest.raises(NotAllowedError, match="not empty"):
        run(board, "Lane: Delete", lane="In Progress")


def test_fixed_lane_cannot_be_deleted(board: Board) -> None:
    with pytest.raises(NotAllowedError, match="fixed lane"):
        run(board, "Lane: Delete", lane="Done")


def test_meaning_of_a_fixed_lane_can_be_extended(board: Board) -> None:
    run(board, "Lane: Edit meaning", lane="Done", text="Finished.\nArchive yearly.")

    assert board.lane("Done").meaning == "Finished.\nArchive yearly."


def test_autonomy_is_written_to_the_lane_file(board: Board, root: Path) -> None:
    run(board, "Lane: Set AI autonomy…", lane="Backlog", autonomy="propose")

    assert board.lane("Backlog").autonomy is Autonomy.PROPOSE
    assert raw(root / "Backlog" / ".lane.yaml") == "ai: propose\n"


def test_autonomy_defaults_to_act(board: Board) -> None:
    assert board.lane("Backlog").autonomy is Autonomy.ACT


def test_unknown_keys_of_the_lane_file_are_preserved(board: Board, root: Path) -> None:
    lane_file = root / "Backlog" / ".lane.yaml"
    lane_file.write_text("owner: me\n", encoding="utf-8")

    run(board, "Lane: Edit meaning", lane="Backlog", text="Ideas.")

    assert raw(lane_file) == "meaning: |\n  Ideas.\nowner: me\n"


def test_unknown_keys_of_the_board_file_are_preserved(board: Board, root: Path) -> None:
    board_file = root / ".board.yaml"
    board_file.write_text("# mine\nlanes: [Backlog, In Progress]\nteam: A\n", "utf-8")

    run(board, "Lane: Move right", lane="Backlog")

    assert raw(board_file) == "# mine\nlanes: [In Progress, Backlog]\nteam: A\n"
