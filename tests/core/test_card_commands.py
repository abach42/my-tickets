from pathlib import Path

import pytest

from helpers import FixedClock, new_card, raw, run, titles
from mytrello.core.board import Board
from mytrello.domain.errors import (
    AlreadyExistsError,
    InvalidNameError,
    NotAllowedError,
    NotFoundError,
)
from mytrello.domain.timestamp import Timestamp


def test_new_card_file_matches_the_spec_format(board: Board, root: Path) -> None:
    run(board, "Card: New", title="Fix login timeout", lane="Backlog")

    expected = (
        "id: T001\n"
        "rank: 1000\n"
        'created: "2026-12-02 10:15"\n'
        'updated: "2026-12-02 10:15"\n'
    )
    assert raw(root / "Backlog" / "Fix_login_timeout.yaml") == expected


def test_new_card_goes_to_the_bottom(board: Board) -> None:
    new_card(board, "First")

    second = new_card(board, "Second")

    assert second.rank == 2000
    assert titles(board, "Backlog") == ["First", "Second"]


def test_new_card_can_go_to_the_top(board: Board) -> None:
    new_card(board, "First")

    run(board, "Card: New", title="Second", lane="Backlog", top=True)

    assert titles(board, "Backlog") == ["Second", "First"]


def test_new_card_with_forbidden_character_is_rejected(board: Board) -> None:
    with pytest.raises(InvalidNameError, match="invalid character '_'"):
        run(board, "Card: New", title="a_b", lane="Backlog")


def test_titles_are_unique_across_lanes_ignoring_case(board: Board) -> None:
    new_card(board, "Fix login", lane="In Progress")

    with pytest.raises(AlreadyExistsError):
        run(board, "Card: New", title="fix LOGIN", lane="Backlog")


def test_lane_can_be_addressed_by_directory_name(board: Board) -> None:
    card = new_card(board, "Task", lane="in_progress")

    assert card.lane == "In Progress"


def test_rename_renames_the_file_and_keeps_the_id(board: Board, root: Path) -> None:
    card = new_card(board, "Old title")

    run(board, "Card: Rename", card=str(card.id), title="New title")

    assert board.card("New title").id == card.id
    assert not (root / "Backlog" / "Old_title.yaml").exists()


def test_rename_to_another_case_of_the_same_title_is_allowed(board: Board) -> None:
    card = new_card(board, "fix login")

    run(board, "Card: Rename", card=str(card.id), title="Fix login")

    assert board.card(str(card.id)).title == "Fix login"


def test_move_places_the_card_at_the_bottom_of_the_target(board: Board) -> None:
    new_card(board, "There", lane="In Progress")
    card = new_card(board, "Mover")

    run(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    assert titles(board, "In Progress") == ["There", "Mover"]
    assert board.card(str(card.id)).id == card.id


def test_move_left_from_the_first_lane_is_not_possible(board: Board) -> None:
    card = new_card(board, "Edge")

    with pytest.raises(NotAllowedError, match="no lane to the left"):
        run(board, "Card: Move left", card=str(card.id))


def test_move_right_goes_to_the_neighbouring_lane(board: Board) -> None:
    card = new_card(board, "Step")

    run(board, "Card: Move right", card=str(card.id))

    assert board.card(str(card.id)).lane == "In Progress"


def test_mark_done_moves_the_card_to_done(board: Board) -> None:
    card = new_card(board, "Finish")

    run(board, "Card: Mark done", card=str(card.id))

    assert board.card(str(card.id)).lane == "Done"


def test_set_pending_moves_the_card_to_pending(board: Board) -> None:
    card = new_card(board, "Wait")

    run(board, "Card: Set pending", card=str(card.id))

    assert board.card(str(card.id)).lane == "Pending"


def test_every_write_sets_updated_but_keeps_created(
    board: Board, clock: FixedClock
) -> None:
    card = new_card(board, "Task")
    clock.current = Timestamp("2026-12-03 08:00")

    run(board, "Card: Edit description", card=str(card.id), text="New text")

    changed = board.card(str(card.id))
    assert (changed.created, changed.updated) == (card.created, clock.current)


def test_empty_card_file_is_completed_on_the_next_write(
    board: Board, root: Path
) -> None:
    new_card(board, "Existing")
    (root / "Backlog" / "Hand_made.yaml").write_bytes(b"")

    run(board, "Card: Edit description", card="Hand made", text="Filled")

    card = board.card("Hand made")
    assert (card.id is not None, card.rank, card.created) == (True, 2000, card.updated)


def test_card_is_found_by_exact_title(board: Board) -> None:
    card = new_card(board, "Find me")

    assert board.card("find me").id == card.id


def test_unknown_card_is_reported(board: Board) -> None:
    with pytest.raises(NotFoundError, match="card 'ZZZZ' not found"):
        board.card("ZZZZ")


def test_delete_removes_the_file(board: Board, root: Path) -> None:
    card = new_card(board, "Gone")

    run(board, "Card: Delete", card=str(card.id))

    assert list((root / "Backlog").glob("*.yaml")) == []


def test_broken_card_is_listed_but_never_written(board: Board, root: Path) -> None:
    (root / "Backlog" / "Broken.yaml").write_text("rank: [1\n", encoding="utf-8")

    with pytest.raises(NotAllowedError, match="broken"):
        run(board, "Card: Edit description", card="Broken", text="x")

    assert board.card("Broken").is_broken


def test_open_file_hands_the_card_file_to_the_opener(
    board: Board, opener: object
) -> None:
    card = new_card(board, "Open me")

    run(board, "Card: Open file", card=str(card.id))

    assert opener.opened == [card.path]
