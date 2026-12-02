from pathlib import Path

from mytrello.domain.card import Card
from mytrello.domain.ranking import (
    GroupPosition,
    RankMove,
    bottom_rank,
    new_neighbours,
    ordering_for,
    rank_between,
    top_rank,
)
from mytrello.domain.timestamp import Timestamp


def card(title: str, rank: int | None, is_urgent: bool = False) -> Card:
    return Card(title, "Backlog", Path(title), rank=rank, is_urgent=is_urgent)


def done(title: str, updated: str) -> Card:
    return Card(title, "Done", Path(title), rank=1, updated=Timestamp(updated))


def titles(cards: list[Card]) -> list[str]:
    return [item.title for item in cards]


def test_urgent_cards_come_first_then_by_rank() -> None:
    cards = [card("a", 1000), card("b", 3000, is_urgent=True), card("c", 500)]

    assert titles(ordering_for("Backlog").arrange(cards)) == ["b", "c", "a"]


def test_equal_ranks_are_ordered_by_title() -> None:
    cards = [card("b", 1000), card("A", 1000)]

    assert titles(ordering_for("Backlog").arrange(cards)) == ["A", "b"]


def test_card_without_rank_is_last() -> None:
    cards = [card("new", None), card("old", 9000)]

    assert titles(ordering_for("Backlog").arrange(cards)) == ["old", "new"]


def test_done_is_ordered_newest_first_ignoring_rank() -> None:
    cards = [done("old", "2026-12-01 10:00"), done("new", "2026-12-02 10:00")]

    assert titles(ordering_for("Done").arrange(cards)) == ["new", "old"]


def test_bottom_rank_is_max_plus_step() -> None:
    assert bottom_rank([1000, 3000]) == 4000


def test_top_rank_is_min_minus_step() -> None:
    assert top_rank([1000, 3000]) == 0


def test_first_card_of_an_empty_lane_gets_one_step() -> None:
    assert bottom_rank([]) == 1000
    assert top_rank([]) == 1000


def test_rank_between_is_the_midpoint() -> None:
    assert rank_between(1000, 2000) == 1500


def test_no_rank_between_adjacent_integers() -> None:
    assert rank_between(1000, 1001) is None


def test_rank_at_an_open_end_is_one_step_away() -> None:
    assert rank_between(None, 1000) == 0
    assert rank_between(1000, None) == 2000


def test_moving_up_takes_the_two_cards_above_as_neighbours() -> None:
    assert new_neighbours(RankMove.UP, GroupPosition(2, 4)) == (0, 1)


def test_moving_down_takes_the_two_cards_below_as_neighbours() -> None:
    assert new_neighbours(RankMove.DOWN, GroupPosition(1, 4)) == (2, 3)


def test_moving_to_the_edges_has_one_neighbour() -> None:
    assert new_neighbours(RankMove.TOP, GroupPosition(2, 4)) == (None, 0)
    assert new_neighbours(RankMove.BOTTOM, GroupPosition(1, 4)) == (3, None)


def test_first_card_cannot_move_up() -> None:
    assert new_neighbours(RankMove.UP, GroupPosition(0, 3)) is None
    assert new_neighbours(RankMove.TOP, GroupPosition(0, 3)) is None


def test_last_card_cannot_move_down() -> None:
    assert new_neighbours(RankMove.DOWN, GroupPosition(2, 3)) is None
    assert new_neighbours(RankMove.BOTTOM, GroupPosition(2, 3)) is None
