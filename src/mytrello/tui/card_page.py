"""The card view's page: header, description, worklog, visible window (05 §5.4)."""

import io
from dataclasses import dataclass

from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

from mytrello.domain.card import Card
from mytrello.domain.settings import BoardSettings
from mytrello.tui.card_render import URGENT_STYLE, label_style
from mytrello.tui.status_line import SEPARATOR, UNKNOWN_ID
from mytrello.tui.worklog_render import render_worklog, waiting_entry

RULE = "═"
INDENT = " "
HEADING_STYLE = "bold"
EMPTY_STYLE = "dim"
NO_DESCRIPTION = "(no description)"
URGENT = "! urgent"


@dataclass(frozen=True)
class CardPage:
    """All lines of the card's page and the line the view opens at."""

    lines: tuple[Text, ...]
    anchor: int | None = None

    def opening(self, height: int) -> "PageWindow":
        """At the entry waiting for the human, else at the end of the worklog."""
        window = PageWindow(0, height, len(self.lines))
        if self.anchor is None:
            return window.to(window.last_offset)
        return window.to(self.anchor)


@dataclass(frozen=True)
class PageWindow:
    """Which lines of a page are visible: first line, height, page length."""

    offset: int
    height: int
    total: int

    @property
    def last_offset(self) -> int:
        """Offset that shows the end of the page."""
        return max(self.total - self.height, 0)

    @property
    def page_step(self) -> int:
        """Lines to scroll for PgUp / PgDn; one line stays visible."""
        return max(self.height - 1, 1)

    def to(self, offset: int) -> "PageWindow":
        """The window at the offset, kept inside the page."""
        kept = min(max(offset, 0), self.last_offset)
        return PageWindow(kept, self.height, self.total)

    def by(self, delta: int) -> "PageWindow":
        """The window moved by a number of lines."""
        return self.to(self.offset + delta)

    def resized(self, height: int, total: int) -> "PageWindow":
        """The same offset on a page or area of another size."""
        return PageWindow(self.offset, height, total).to(self.offset)

    def visible[T](self, lines: tuple[T, ...]) -> tuple[T, ...]:
        """The visible part of the lines."""
        return lines[self.offset : self.offset + self.height]


def render_page(card: Card, settings: BoardSettings, width: int) -> CardPage:
    """The whole card as lines of the given width."""
    rule = Text(RULE * width)
    lines = [*_header(card, settings, width), rule, *_description(card, width)]
    lines.extend([rule, _heading(f"Worklog ({len(card.worklog.entries)})")])
    worklog = render_worklog(card.worklog, width)
    waiting = waiting_entry(card.worklog)
    anchor = None
    if waiting is not None:
        anchor = len(lines) + worklog.starts[waiting]
    return CardPage((*lines, *worklog.lines), anchor)


def markdown_lines(text: str, width: int) -> list[Text]:
    """Markdown rendered by Rich into styled lines of at most the width."""
    console = Console(file=io.StringIO(), width=width, force_terminal=True)
    rows = console.render_lines(Markdown(text), console.options, pad=False)
    return [
        Text.assemble(*((segment.text, segment.style or "") for segment in row))
        for row in rows
    ]


def _header(card: Card, settings: BoardSettings, width: int) -> list[Text]:
    right = Text(SEPARATOR.join([str(card.id or UNKNOWN_ID), card.lane]))
    if card.is_urgent:
        right.append_text(Text.assemble(SEPARATOR, (URGENT, URGENT_STYLE)))
    title = Text.assemble(INDENT, (card.title, HEADING_STYLE))
    gap = max(width - title.cell_len - right.cell_len - 1, 1)
    lines = [Text.assemble(title, " " * gap, right)]
    if card.labels:
        labels = [
            Text(name, label_style(settings.color_of(name))) for name in card.labels
        ]
        lines.append(Text(INDENT) + Text("  ").join(labels))
    return lines


def _description(card: Card, width: int) -> list[Text]:
    heading = _heading("Description")
    if not card.description.strip():
        return [heading, Text.assemble(INDENT, (NO_DESCRIPTION, EMPTY_STYLE))]
    body = markdown_lines(card.description, max(width - len(INDENT), 1))
    return [heading, *(Text(INDENT) + line for line in body)]


def _heading(text: str) -> Text:
    return Text.assemble(INDENT, (text, HEADING_STYLE))
