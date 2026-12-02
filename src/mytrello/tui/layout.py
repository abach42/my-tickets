"""Lane widths and horizontal scrolling of the board view (05 §5.3)."""

from collections.abc import Sequence
from dataclasses import dataclass

SEPARATOR_WIDTH = 1
COLLAPSED_WIDTH = 1
RIGHT_BORDER = 1
NARROWEST = 1


@dataclass(frozen=True)
class Column:
    """One lane on screen: lane index, content width, shown as a strip or not."""

    lane: int
    width: int
    is_collapsed: bool


@dataclass(frozen=True)
class LaneWindow:
    """The lanes on screen and how many are hidden on either side."""

    columns: tuple[Column, ...]
    first: int
    hidden_left: int
    hidden_right: int


@dataclass(frozen=True)
class WidthRequest:
    """What the window needs: lanes shown collapsed, screen width, minimum width."""

    collapsed: tuple[bool, ...]
    total: int
    min_width: int


def lane_window(request: WidthRequest, selected: int, first: int) -> LaneWindow:
    """Lanes that fit, following the selection; expanded lanes share the width.

    Every lane takes its content width plus one separator on its left; the
    board ends with a right border. Expanded lanes never get narrower than the
    minimum width; if not all lanes fit, the window scrolls horizontally and
    moves only as far as needed to keep the selected lane visible.
    """
    needs = [_need(collapsed, request.min_width) for collapsed in request.collapsed]
    fit = _Fit(needs, request.total - RIGHT_BORDER)
    start = fit.start(selected, first)
    end = fit.end(start)
    start = fit.pull_back(start, end)
    columns = _columns(request.collapsed[start:end], start, fit.space)
    return LaneWindow(columns, start, start, len(needs) - end)


def _need(is_collapsed: bool, min_width: int) -> int:
    if is_collapsed:
        return COLLAPSED_WIDTH + SEPARATOR_WIDTH
    return min_width + SEPARATOR_WIDTH


@dataclass(frozen=True)
class _Fit:
    """Which ranges of lanes fit into the space."""

    needs: Sequence[int]
    space: int

    def fits(self, start: int, end: int) -> bool:
        """Whether lanes start..end-1 fit."""
        return sum(self.needs[start:end]) <= self.space

    def start(self, selected: int, first: int) -> int:
        """First lane: as before, moved just enough to show the selected lane."""
        start = min(first, selected)
        while start < selected and not self.fits(start, selected + 1):
            start += 1
        return start

    def end(self, start: int) -> int:
        """One past the last lane that fits after `start`; at least one lane."""
        end = start + 1
        while end < len(self.needs) and self.fits(start, end + 1):
            end += 1
        return end

    def pull_back(self, start: int, end: int) -> int:
        """First lane moved left while there is room (no gap at the right end)."""
        while start > 0 and self.fits(start - 1, end):
            start -= 1
        return start


def _columns(flags: Sequence[bool], start: int, space: int) -> tuple[Column, ...]:
    expanded = list(flags).count(False)
    strips = (len(flags) - expanded) * COLLAPSED_WIDTH
    content = space - len(flags) * SEPARATOR_WIDTH - strips
    base, extra = divmod(content, max(expanded, 1))
    columns: list[Column] = []
    rank = 0
    for lane, is_collapsed in enumerate(flags, start):
        width = base + int(rank < extra)
        rank += int(not is_collapsed)
        width = max(width, NARROWEST)
        if is_collapsed:
            width = COLLAPSED_WIDTH
        columns.append(Column(lane, width, is_collapsed))
    return tuple(columns)
