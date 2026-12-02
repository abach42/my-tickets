from helpers import new_card, run
from mytrello.core.board import Board
from mytrello.tui.snapshot import card_key, take_snapshot
from mytrello.tui.view_state import (
    ViewState,
    filtered_by,
    focus_card,
    selected_card,
    shown_cards,
    step_card,
    step_lane,
)


def titled(state: ViewState, board: Board) -> str | None:
    card = selected_card(state, take_snapshot(board))
    return card and card.title


def test_the_first_card_of_the_first_lane_is_selected_at_start(board: Board) -> None:
    new_card(board, "One")

    assert titled(ViewState(), board) == "One"


def test_arrow_down_selects_the_next_card(board: Board) -> None:
    new_card(board, "One")
    new_card(board, "Two")

    state = step_card(ViewState(), take_snapshot(board), 1)

    assert titled(state, board) == "Two"


def test_the_selection_stops_at_the_last_card(board: Board) -> None:
    new_card(board, "One")

    state = step_card(ViewState(), take_snapshot(board), 5)

    assert titled(state, board) == "One"


def test_arrow_right_selects_the_next_lane(board: Board) -> None:
    new_card(board, "One")
    new_card(board, "Busy", "In Progress")

    state = step_lane(ViewState(), take_snapshot(board), 1)

    assert titled(state, board) == "Busy"


def test_the_selection_stays_on_its_card_when_a_card_is_added_above(
    board: Board,
) -> None:
    new_card(board, "One")
    new_card(board, "Two")
    state = step_card(ViewState(), take_snapshot(board), 1)

    run(board, "Card: New", title="Zero", lane="Backlog", top=True)

    assert titled(state, board) == "Two"


def test_the_selection_keeps_its_position_when_its_card_leaves(board: Board) -> None:
    new_card(board, "One")
    new_card(board, "Two")
    new_card(board, "Three")
    state = step_card(ViewState(), take_snapshot(board), 1)

    run(board, "Card: Mark done", card="Two")

    assert titled(state, board) == "Three"


def test_focus_selects_a_card_in_another_lane(board: Board) -> None:
    new_card(board, "One")
    busy = new_card(board, "Busy", "In Progress")

    state = focus_card(ViewState(), take_snapshot(board), card_key(busy))

    assert titled(state, board) == "Busy"


def test_the_label_filter_hides_cards_without_the_label(labelled: Board) -> None:
    new_card(labelled, "One")
    run(labelled, "Card: New", title="Two", lane="Backlog", labels=("bug",))

    state = filtered_by(ViewState(), "bug")

    backlog = take_snapshot(labelled).lanes[0]
    assert [card.title for card in shown_cards(backlog, state)] == ["Two"]


def test_done_shows_only_the_twenty_most_recent_cards(board: Board) -> None:
    for number in range(22):
        run(board, "Card: New", title=f"Card {number}", lane="Done")

    done = take_snapshot(board).lanes[-1]

    assert len(shown_cards(done, ViewState())) == 20
