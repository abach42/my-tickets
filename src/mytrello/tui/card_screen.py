"""The card view (05 §5.4); phase 3 shows header and description, phase 4 the rest."""

from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from mytrello.domain.card import Card
from mytrello.domain.settings import BoardSettings
from mytrello.tui.card_render import URGENT_STYLE, label_style
from mytrello.tui.panel import PanelEntry, render_panel
from mytrello.tui.status_line import SEPARATOR, UNKNOWN_ID

BACK = PanelEntry("Esc", "Back to board")
PANEL_ID = "panel"


class CardScreen(Screen[None]):
    """Card view: the whole card on one scrollable page; Esc returns to the board."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "back", "Back")]

    def __init__(self, card: Card, settings: BoardSettings) -> None:
        super().__init__()
        self._card = card
        self._settings = settings

    def compose(self) -> ComposeResult:
        """Card page and command panel."""
        with VerticalScroll():
            yield Static(self._page())
        yield Static(id=PANEL_ID)

    def on_mount(self) -> None:
        """Draw the panel for the current width."""
        lines = render_panel([BACK], self.size.width)
        self.query_one(f"#{PANEL_ID}", Static).update(Text("\n").join(lines))

    def action_back(self) -> None:
        """Return to the board view."""
        self.app.pop_screen()

    def _page(self) -> Text:
        card = self._card
        head = Text.assemble(" ", (card.title, "bold"), "   ")
        head.append(SEPARATOR.join([str(card.id or UNKNOWN_ID), card.lane]))
        if card.is_urgent:
            head.append_text(Text.assemble(SEPARATOR, ("! urgent", URGENT_STYLE)))
        labels = [
            Text(label, label_style(self._settings.color_of(label)))
            for label in card.labels
        ]
        page = Text("\n").join([head, Text(" ") + Text("  ").join(labels)])
        page.append(f"\n\n Description\n {card.description}\n")
        page.append(f"\n Worklog ({len(card.worklog.entries)})\n")
        return page
