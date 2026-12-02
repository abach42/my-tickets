import pytest

from mytrello.tui.layout import LaneWindow, WidthRequest, lane_window

WIDTH = 110
MIN_WIDTH = 20


def window(expanded: int, selected: int = 0, first: int = 0) -> LaneWindow:
    request = WidthRequest((False,) * expanded + (True,), WIDTH, MIN_WIDTH)
    return lane_window(request, selected, first)


@pytest.mark.parametrize(("lanes", "width"), [(3, 34), (4, 25), (5, 20)])
def test_expanded_lanes_share_110_columns_as_in_the_width_table(
    lanes: int, width: int
) -> None:
    columns = window(lanes).columns

    assert min(column.width for column in columns[:-1]) == width


def test_lanes_and_borders_fill_the_whole_width() -> None:
    columns = window(4).columns

    assert sum(column.width + 1 for column in columns) + 1 == WIDTH


def test_a_collapsed_lane_is_a_strip_of_one_column_between_borders() -> None:
    columns = window(4).columns

    assert (columns[-1].width, columns[-1].is_collapsed) == (1, True)


def test_six_expanded_lanes_do_not_fit_and_scroll() -> None:
    result = window(6)

    assert (result.hidden_left, result.hidden_right) == (0, 2)


def test_scrolling_follows_the_selection_to_the_right() -> None:
    result = window(6, selected=5)

    assert 5 in [column.lane for column in result.columns]
    assert result.hidden_left == 1


def test_moving_left_inside_the_window_does_not_scroll_back() -> None:
    result = window(6, selected=3, first=1)

    assert result.first == 1


def test_selecting_a_lane_left_of_the_window_scrolls_to_it() -> None:
    result = window(6, selected=0, first=2)

    assert result.first == 0


def test_expanded_lanes_never_get_narrower_than_the_minimum() -> None:
    result = window(7, selected=3)

    assert (
        min(column.width for column in result.columns if not column.is_collapsed)
        >= MIN_WIDTH
    )
