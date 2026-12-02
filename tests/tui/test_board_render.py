from helpers import new_card, run
from mytrello.core.board import Board
from mytrello.tui.board_render import Area, render_board, scrolled
from mytrello.tui.snapshot import take_snapshot
from mytrello.tui.view_state import ViewState, step_card

AREA = Area(110, 12)


def lines(board: Board, state: ViewState | None = None) -> list[str]:
    snapshot = take_snapshot(board)
    shown = render_board(snapshot, state or ViewState(), AREA)
    return [line.plain for line in shown]


def test_every_line_of_the_board_is_exactly_110_columns_wide(labelled: Board) -> None:
    new_card(labelled, "Fix login timeout")

    assert {len(line) for line in lines(labelled)} == {110}


def test_lane_headers_show_name_and_card_count(labelled: Board) -> None:
    new_card(labelled, "One")
    new_card(labelled, "Two")

    assert lines(labelled)[0].startswith("┌ Backlog (2) ───")


def test_the_selected_card_carries_the_selection_mark(labelled: Board) -> None:
    new_card(labelled, "Fix login timeout")

    assert lines(labelled)[1].startswith("│▶  Fix login timeout")


def test_done_is_a_collapsed_strip_with_its_name_and_count(labelled: Board) -> None:
    strip = [line[-2] for line in lines(labelled)[1:7]]

    assert "".join(strip) == "Done 0"


def test_hidden_lanes_are_counted_at_the_edges(board: Board) -> None:
    for name in ("C", "D", "E", "F"):
        run(board, "Lane: New", name=name)

    assert lines(board)[-1].endswith("3 ▶┘")


def test_a_lane_scrolls_to_keep_the_selected_card_visible(board: Board) -> None:
    for number in range(8):
        new_card(board, f"Card {number}")
    snapshot = take_snapshot(board)
    state = step_card(ViewState(), snapshot, 7)

    shown = lines(board, scrolled(state, snapshot, AREA))

    assert any("▶  Card 7" in line for line in shown)
    assert not any("Card 0" in line for line in shown)
