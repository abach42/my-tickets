"""Framed text blocks of the card view: thin, heavy or double frames (05 §5.4)."""

import textwrap
from dataclasses import dataclass

from rich.text import Text

CORNER_GAP = 2
RIGHT_TAIL = 3
SIDE_WIDTH = 4


@dataclass(frozen=True)
class Frame:
    """The characters of one frame style."""

    top_left: str
    top_right: str
    bottom_left: str
    bottom_right: str
    horizontal: str
    vertical: str


THIN = Frame("┌", "┐", "└", "┘", "─", "│")
HEAVY = Frame("┏", "┓", "┗", "┛", "━", "┃")
DOUBLE = Frame("╔", "╗", "╚", "╝", "═", "║")


@dataclass(frozen=True)
class BlockLook:
    """How a block is drawn: frame, color, header text and an optional right part."""

    frame: Frame
    style: str
    title: str
    right: Text | None = None
    body_style: str = ""


def framed_block(look: BlockLook, body: str, width: int) -> list[Text]:
    """Header, wrapped body lines and bottom line, each `width` cells wide."""
    inner = max(width - SIDE_WIDTH, 1)
    rows = [_body_line(look, row, inner) for row in wrap_text(body, inner)]
    lines = [_header(look, width), *rows, _bottom(look, width)]
    for line in lines:
        line.truncate(width, pad=True)
    return lines


def wrap_text(text: str, width: int) -> list[str]:
    """The text wrapped at the width; blank lines and line breaks are kept."""
    rows: list[str] = []
    for paragraph in text.splitlines() or [""]:
        rows.extend(textwrap.wrap(paragraph, width) or [""])
    return rows


def _header(look: BlockLook, width: int) -> Text:
    frame = look.frame
    head = Text.assemble((f"{frame.top_left} ", look.style), (look.title, look.style))
    tail = Text(frame.top_right, look.style)
    if look.right is not None:
        tail = Text.assemble(
            " ", look.right, " ", (frame.horizontal * RIGHT_TAIL, look.style), tail
        )
    fill = max(width - head.cell_len - tail.cell_len - 1, 1)
    return Text.assemble(head, " ", (frame.horizontal * fill, look.style), tail)


def _body_line(look: BlockLook, row: str, inner: int) -> Text:
    side = look.frame.vertical
    return Text.assemble(
        (f"{side} ", look.style),
        (row.ljust(inner), look.body_style),
        (f" {side}", look.style),
    )


def _bottom(look: BlockLook, width: int) -> Text:
    frame = look.frame
    middle = frame.horizontal * max(width - CORNER_GAP, 0)
    return Text(f"{frame.bottom_left}{middle}{frame.bottom_right}", look.style)
