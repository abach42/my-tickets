"""A card in a lane of the board view: wrapped title, labels, counters (05 §5.3)."""

import textwrap
from dataclasses import dataclass

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.domain.settings import BoardSettings, LabelColor
from mytrello.session.proposal import Proposal
from mytrello.tui.ghosts import GHOST_STYLE, TITLE, CardGhost

PREFIX_WIDTH = 3
MAX_TITLE_LINES = 3
SELECTION_MARK = "▶"
AI_CURSOR_MARK = "◆"
AI_CURSOR_STYLE = "bold medium_purple1"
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
    """How a card is drawn: width, selected or not, label colors, AI ghosts.

    `has_ai_cursor` puts the AI cursor `◆` in front of it (07 §7.6).
    """

    width: int
    is_selected: bool
    settings: BoardSettings
    ghosts: tuple[CardGhost, ...] = ()
    has_ai_cursor: bool = False

    @property
    def is_urgent_proposed(self) -> bool:
        """Whether the AI proposes to mark the card urgent."""
        return any(ghost.is_urgent for ghost in self.ghosts)


def label_style(color: LabelColor) -> str:
    """Rich style of a label color."""
    return LABEL_STYLES[color]


def render_card(card: Card, look: CardLook) -> list[Text]:
    """The lines of a card, each exactly `look.width` cells wide."""
    rows = title_rows(card.title, look.width - PREFIX_WIDTH)
    lines = [_title_line(_marks(card, look), rows[0], look)]
    lines.extend(_title_line(Text(" " * PREFIX_WIDTH), row, look) for row in rows[1:])
    lines.extend(_proposed_titles(look))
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
    """Selection and AI cursor (`▶◆` when both), then the urgent column."""
    marks = Text.assemble(*_pointers(look), _urgent(card, look))
    marks.truncate(PREFIX_WIDTH)
    return marks


def _pointers(look: CardLook) -> list[Text]:
    pointers: list[Text] = []
    if look.is_selected:
        pointers.append(Text(SELECTION_MARK, MARK_STYLE))
    if look.has_ai_cursor:
        pointers.append(Text(AI_CURSOR_MARK, AI_CURSOR_STYLE))
    return pointers or [Text(" ")]


def _urgent(card: Card, look: CardLook) -> Text:
    urgent = Text("  ")
    if look.is_urgent_proposed:
        urgent = Text(URGENT_MARK + "?", GHOST_STYLE)
    if card.is_urgent:
        urgent = Text(URGENT_MARK + " ", URGENT_STYLE)
    return urgent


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
    extras = [_counters(card), *(ghost.chip_text() for ghost in look.ghosts)]
    for extra in extras:
        if not extra.plain:
            continue
        line.append(GAP)
        line.append_text(extra)
    return line


def _proposed_titles(look: CardLook) -> list[Text]:
    width = look.width - PREFIX_WIDTH
    titles = [ghost.title for ghost in look.ghosts if ghost.title]
    return [
        Text(" " * PREFIX_WIDTH) + Text(row, GHOST_STYLE)
        for title in titles
        for row in title_rows(f"→ {title}", width)
    ]


def new_card_lines(proposal: Proposal, width: int) -> list[Text]:
    """A faint card for a proposed new card: `+?` and its wrapped title."""
    title = proposal.command.arguments().optional_text(TITLE)
    rows = title_rows(title, width - PREFIX_WIDTH)
    lines = [Text(" +?", GHOST_STYLE) + Text(rows[0], GHOST_STYLE)]
    lines.extend(Text(" " * PREFIX_WIDTH + row, GHOST_STYLE) for row in rows[1:])
    for line in lines:
        line.truncate(width, pad=True)
    return lines


def _counters(card: Card) -> Text:
    parts: list[Text] = []
    if card.open_tasks:
        parts.append(Text(f"ai:{card.open_tasks}", COUNTER_STYLE))
    if card.questions:
        parts.append(Text(f"?{card.questions}", URGENT_STYLE))
    if card.is_broken:
        parts.append(Text(BROKEN, BROKEN_STYLE))
    return Text(" ").join(parts)
