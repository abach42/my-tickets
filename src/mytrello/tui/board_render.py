"""The board view as text: a pure function of snapshot, view state and size.

Phase 5 writes `screen.txt` and draws ghosts from the same functions.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.tui.card_render import CardLook, new_card_lines, render_card
from mytrello.tui.ghosts import card_ghost, card_proposals, is_placed_on_top, new_cards
from mytrello.tui.layout import Column, LaneWindow, WidthRequest, lane_window
from mytrello.tui.snapshot import BoardSnapshot, LaneView, card_key
from mytrello.tui.view_state import (
    ViewState,
    card_index,
    filtered_count,
    lane_index,
    shown_cards,
)

BORDER_ROWS = 2
CARD_GAP = 1
HEADER_STYLE = "bold"
SELECTED_HEADER_STYLE = "bold reverse"
STRIP_STYLE = "dim"
LINE_STYLE = "grey35"
TEXT_STYLE = "grey85"


@dataclass(frozen=True)
class Area:
    """Size of the board area in cells."""

    width: int
    height: int

    @property
    def body_height(self) -> int:
        """Rows between the top and the bottom border."""
        return max(self.height - BORDER_ROWS, 0)


def board_window(snapshot: BoardSnapshot, state: ViewState, width: int) -> LaneWindow:
    """The lanes on screen; the selected lane is always expanded."""
    return _Painter(snapshot, state).window(width)


def scrolled(state: ViewState, snapshot: BoardSnapshot, area: Area) -> ViewState:
    """The state scrolled so that the selected lane and card are visible."""
    return _Painter(snapshot, state).scrolled(area)


def render_board(snapshot: BoardSnapshot, state: ViewState, area: Area) -> list[Text]:
    """All lines of the board area: top border, lanes, bottom border."""
    return _Painter(snapshot, state).lines(area)


def _top_showing(heights: Sequence[int], top: int, height: int) -> int:
    """First card to show so that the last of `heights` fits below it."""
    last = len(heights) - 1
    top = min(top, last)
    while top < last and sum(heights[top:]) > height:
        top += 1
    return top


@dataclass(frozen=True)
class _Painter:
    """Draws one snapshot in one view state."""

    snapshot: BoardSnapshot
    state: ViewState

    @property
    def selected(self) -> int:
        """Index of the selected lane."""
        return lane_index(self.state, self.snapshot)

    def window(self, width: int) -> LaneWindow:
        """The lanes on screen; the selected lane is always expanded."""
        collapsed = tuple(
            view.is_collapsed and number != self.selected
            for number, view in enumerate(self.snapshot.lanes)
        )
        request = WidthRequest(
            collapsed, width, self.snapshot.settings.min_column_width
        )
        return lane_window(request, self.selected, self.state.first_lane)

    def scrolled(self, area: Area) -> ViewState:
        """The state scrolled so that the selected lane and card are visible."""
        window = self.window(area.width)
        moved = _Painter(self.snapshot, replace(self.state, first_lane=window.first))
        view = self.snapshot.lanes[self.selected]
        index = card_index(moved.state, view)
        if index is None:
            return moved.state
        column = next(
            column for column in window.columns if column.lane == self.selected
        )
        heights = moved.card_heights(view, column.width)[: index + 1]
        top = _top_showing(heights, moved.state.top(view.lane.name), area.body_height)
        return moved.state.with_top(view.lane.name, top)

    def card_heights(self, view: LaneView, width: int) -> list[int]:
        """Rows each shown card of the lane takes, including the gap below it."""
        cards = shown_cards(view, self.state)
        return [
            len(render_card(card, self.look(card, width, False))) + CARD_GAP
            for card in cards
        ]

    def look(self, card: Card, width: int, is_selected: bool) -> CardLook:
        """How the card is drawn, with the ghosts of the AI's proposals for it."""
        proposals = card_proposals(self.snapshot.proposals, card)
        ghosts = tuple(card_ghost(proposal.command) for proposal in proposals)
        has_cursor = (
            bool(self.state.ai_cursor) and card_key(card) == self.state.ai_cursor
        )
        settings = self.snapshot.settings
        return CardLook(width, is_selected, settings, ghosts, has_cursor)

    def lines(self, area: Area) -> list[Text]:
        """All lines of the board area."""
        window = self.window(area.width)
        height = area.body_height
        columns = [self.column_lines(column, height) for column in window.columns]
        rows = [_row([lines[row] for lines in columns]) for row in range(height)]
        return [self.top_border(window), *rows, _bottom_border(window)]

    def column_lines(self, column: Column, height: int) -> list[Text]:
        """The body lines of one column, cut and padded to the height and width."""
        lines = _strip_lines(self.snapshot.lanes[column.lane], self.state)
        if not column.is_collapsed:
            lines = self.lane_lines(column)
        lines = lines[:height]
        lines.extend(Text() for _ in range(height - len(lines)))
        for line in lines:
            line.truncate(column.width, pad=True)
        return lines

    def lane_lines(self, column: Column) -> list[Text]:
        """The cards of an expanded lane from its first shown card on."""
        view = self.snapshot.lanes[column.lane]
        selected: int | None = None
        if column.lane == self.selected:
            selected = card_index(self.state, view)
        top = self.state.top(view.lane.name)
        above, below = self.new_card_ghosts(view, column.width)
        lines: list[Text] = []
        if top == 0:
            lines.extend(above)
        for index, card in enumerate(shown_cards(view, self.state)[top:], top):
            look = self.look(card, column.width, index == selected)
            lines.extend([*render_card(card, look), Text()])
        return [*lines, *below]

    def new_card_ghosts(
        self, view: LaneView, width: int
    ) -> tuple[list[Text], list[Text]]:
        """Faint proposed new cards of the lane: those placed on top, the others."""
        placed: dict[bool, list[Text]] = {True: [], False: []}
        for proposal in new_cards(self.snapshot.proposals, view.lane.name):
            lines = [*new_card_lines(proposal, width), Text()]
            placed[is_placed_on_top(proposal)].extend(lines)
        return placed[True], placed[False]

    def top_border(self, window: LaneWindow) -> Text:
        """Top border with the lane headers."""
        corners = ["┌", *["┬"] * (len(window.columns) - 1)]
        line = Text(style=TEXT_STYLE)
        for corner, column in zip(corners, window.columns, strict=True):
            line.append(corner, LINE_STYLE)
            line.append_text(self.header(column))
        line.append("┐", LINE_STYLE)
        return line

    def header(self, column: Column) -> Text:
        """`Lane (count)` followed by the border; a plain border for strips."""
        if column.is_collapsed:
            return Text("─" * column.width, LINE_STYLE)
        view = self.snapshot.lanes[column.lane]
        style = HEADER_STYLE
        if column.lane == self.selected:
            style = SELECTED_HEADER_STYLE
        title = f"{view.lane.name} ({filtered_count(view, self.state)})"
        header = Text.assemble(" ", (title, style), " ")
        header.truncate(column.width)
        header.append("─" * (column.width - header.cell_len), LINE_STYLE)
        return header


def _strip_lines(view: LaneView, state: ViewState) -> list[Text]:
    count = str(filtered_count(view, state))
    return [Text(char, STRIP_STYLE) for char in f"{view.lane.name} {count}"]


def _row(cells: Sequence[Text]) -> Text:
    line = Text(style=TEXT_STYLE)
    line.append("│", LINE_STYLE)
    for cell in cells:
        line.append_text(cell)
        line.append("│", LINE_STYLE)
    return line


def _bottom_border(window: LaneWindow) -> Text:
    segments = "┴".join("─" * column.width for column in window.columns)
    line = f"└{segments}┘"
    if window.hidden_left:
        marker = f"◀ {window.hidden_left}"
        line = line[:1] + marker + line[1 + len(marker) :]
    if window.hidden_right:
        marker = f"{window.hidden_right} ▶"
        line = line[: -1 - len(marker)] + marker + line[-1:]
    return Text(line, LINE_STYLE)
