"""A card in a lane of the board view: wrapped title, labels, counters (05 §5.3)."""

import textwrap
from dataclasses import dataclass

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.domain.settings import BoardSettings, LabelColor

PREFIX_WIDTH = 3
MAX_TITLE_LINES = 3
SELECTION_MARK = "▶"
URGENT_MARK = "!"
ELLIPSIS = "…"
GAP = "  "
BROKEN = "broken"
SELECTED_STYLE = "bold"
MARK_STYLE = "bold cyan"
URGENT_STYLE = "bold red"
COUNTER_STYLE = "bold magenta"
BROKEN_STYLE = "red"
LABEL_STYLES = {
    LabelColor.RED: "red",
    LabelColor.ORANGE: "dark_orange",
    LabelColor.YELLOW: "yellow",
    LabelColor.GREEN: "green",
    LabelColor.BLUE: "dodger_blue1",
    LabelColor.PURPLE: "medium_purple1",
    LabelColor.GRAY: "grey58",
}


@dataclass(frozen=True)
class CardLook:
    """How a card is drawn: content width, selected or not, label colors."""

    width: int
    is_selected: bool
    settings: BoardSettings


def label_style(color: LabelColor) -> str:
    """Rich style of a label color."""
    return LABEL_STYLES[color]


def render_card(card: Card, look: CardLook) -> list[Text]:
    """The lines of a card, each exactly `look.width` cells wide."""
    rows = title_rows(card.title, look.width - PREFIX_WIDTH)
    lines = [_title_line(_marks(card, look), rows[0], look)]
    lines.extend(_title_line(Text(" " * PREFIX_WIDTH), row, look) for row in rows[1:])
    meta = _meta_line(card, look)
    if meta.cell_len > PREFIX_WIDTH:
        lines.append(meta)
    for line in lines:
        line.truncate(look.width, pad=True)
    return lines


def title_rows(title: str, width: int) -> list[str]:
    """The title wrapped at the width; at most 3 lines, the last one ending in `…`."""
    rows = textwrap.wrap(title, max(width, 1)) or [""]
    if len(rows) <= MAX_TITLE_LINES:
        return rows
    last = rows[MAX_TITLE_LINES - 1][: max(width - 1, 0)] + ELLIPSIS
    return [*rows[: MAX_TITLE_LINES - 1], last]


def _marks(card: Card, look: CardLook) -> Text:
    selection = Text(" ")
    if look.is_selected:
        selection = Text(SELECTION_MARK, MARK_STYLE)
    urgent = Text(" ")
    if card.is_urgent:
        urgent = Text(URGENT_MARK, URGENT_STYLE)
    return Text.assemble(selection, urgent, " ")


def _title_line(prefix: Text, row: str, look: CardLook) -> Text:
    style = ""
    if look.is_selected:
        style = SELECTED_STYLE
    return prefix + Text(row, style)


def _meta_line(card: Card, look: CardLook) -> Text:
    line = Text(" " * PREFIX_WIDTH)
    labels = [
        Text(label, label_style(look.settings.color_of(label))) for label in card.labels
    ]
    line.append_text(Text(" ").join(labels))
    counters = _counters(card)
    if counters.plain:
        line.append(GAP)
        line.append_text(counters)
    return line


def _counters(card: Card) -> Text:
    parts: list[Text] = []
    if card.open_tasks:
        parts.append(Text(f"ai:{card.open_tasks}", COUNTER_STYLE))
    if card.questions:
        parts.append(Text(f"?{card.questions}", URGENT_STYLE))
    if card.is_broken:
        parts.append(Text(BROKEN, BROKEN_STYLE))
    return Text(" ").join(parts)
