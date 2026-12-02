from pathlib import Path

import pytest

from helpers import new_card, run, titles
from mytrello.core.board import Board
from mytrello.domain.errors import NotAllowedError


def three_cards(board: Board) -> None:
    for title in ("A", "B", "C"):
        new_card(board, title)


def ranks(board: Board) -> list[int | None]:
    return [card.rank for card in board.cards(board.lane("Backlog"))]


def test_move_up_assigns_the_midpoint(board: Board) -> None:
    three_cards(board)

    run(board, "Card: Move up", card="C")

    assert titles(board, "Backlog") == ["A", "C", "B"]
    assert board.card("C").rank == 1500


def test_move_down_assigns_the_midpoint(board: Board) -> None:
    three_cards(board)

    run(board, "Card: Move down", card="A")

    assert titles(board, "Backlog") == ["B", "A", "C"]


def test_move_to_top_and_bottom(board: Board) -> None:
    three_cards(board)

    run(board, "Card: Move to top", card="C")
    run(board, "Card: Move to bottom", card="C")

    assert titles(board, "Backlog") == ["A", "B", "C"]
    assert board.card("C").rank == 3000


def test_moving_beyond_the_edge_changes_nothing(board: Board) -> None:
    three_cards(board)

    run(board, "Card: Move up", card="A")

    assert ranks(board) == [1000, 2000, 3000]


def test_lane_is_renumbered_when_no_gap_is_left(board: Board, root: Path) -> None:
    three_cards(board)
    path = root / "Backlog" / "B.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("2000", "1001"), "utf-8")

    run(board, "Card: Move up", card="C")

    assert titles(board, "Backlog") == ["A", "C", "B"]
    assert ranks(board) == [1000, 1500, 2000]


def test_urgent_card_cannot_move_below_non_urgent_ones(board: Board) -> None:
    three_cards(board)
    run(board, "Card: Mark urgent", card="B")

    run(board, "Card: Move down", card="B")

    assert titles(board, "Backlog") == ["B", "A", "C"]


def test_mark_urgent_places_the_card_on_top_above_other_urgent_cards(
    board: Board,
) -> None:
    three_cards(board)
    run(board, "Card: Mark urgent", card="B")

    run(board, "Card: Mark urgent", card="C")

    assert titles(board, "Backlog") == ["C", "B", "A"]
    assert board.card("C").rank == -1000


def test_clear_urgent_keeps_the_rank(board: Board) -> None:
    three_cards(board)
    run(board, "Card: Mark urgent", card="C")

    run(board, "Card: Clear urgent", card="C")

    assert titles(board, "Backlog") == ["C", "A", "B"]
    assert not board.card("C").is_urgent


def test_clear_urgent_removes_the_field(board: Board) -> None:
    card = new_card(board, "A")
    run(board, "Card: Mark urgent", card="A")

    run(board, "Card: Clear urgent", card="A")

    assert "urgent" not in card.path.read_text(encoding="utf-8")


def test_done_has_no_manual_order(board: Board) -> None:
    new_card(board, "Finished", lane="Done")

    with pytest.raises(NotAllowedError, match="ordered by date"):
        run(board, "Card: Move up", card="Finished")
