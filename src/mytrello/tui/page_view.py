"""The open card's page: rendering at the current size and the visible window."""

from collections.abc import Callable

from rich.text import Text
from textual import events
from textual.widget import Widget

from mytrello.tui.board_render import Area
from mytrello.tui.card_controller import CardController
from mytrello.tui.card_page import CardPage, PageWindow, render_page
from mytrello.tui.ghosts import card_proposals, proposal_blocks

LINE_BREAK = Text("\n")

type Scroll = Callable[[PageWindow], PageWindow]
SCROLLS: dict[str, Scroll] = {
    "up": lambda window: window.by(-1),
    "down": lambda window: window.by(1),
    "pageup": lambda window: window.by(-window.page_step),
    "pagedown": lambda window: window.by(window.page_step),
    "home": lambda window: window.to(0),
    "end": lambda window: window.to(window.last_offset),
}


class PageView:
    """The open card's page at the current size and the visible window."""

    def __init__(self, controller: CardController) -> None:
        self._controller = controller
        self._area = Area(0, 0)
        self._page = CardPage(())
        self._window = PageWindow(0, 0, 0)
        self._entries: int | None = None
        self._is_scrolled = False

    @property
    def window(self) -> PageWindow:
        """The visible part of the page."""
        return self._window

    def resize(self, area: Area) -> None:
        """The page area got a new size."""
        self._area = area
        self.rebuild()

    def rebuild(self) -> None:
        """Draw the card again.

        The window is placed as on opening until the human scrolls, and again
        after a new worklog entry.
        """
        card = self._controller.selected_card()
        if card is None:
            return
        snapshot = self._controller.snapshot
        page = render_page(card, snapshot.settings, self._area.width)
        ghosts = proposal_blocks(
            card_proposals(snapshot.proposals, card), self._area.width
        )
        self._page = CardPage((*page.lines, *ghosts), page.anchor)
        self._window = self._placed(len(card.worklog.entries))

    def scroll(self, move: Scroll) -> None:
        """Move the visible window; from now on it keeps its place."""
        self._window = move(self._window)
        self._is_scrolled = True

    def lines(self) -> tuple[Text, ...]:
        """The visible lines."""
        return self._window.visible(self._page.lines)

    def _placed(self, entries: int) -> PageWindow:
        height, total = self._area.height, len(self._page.lines)
        if self._is_scrolled and entries == self._entries:
            return self._window.resized(height, total)
        self._entries = entries
        self._is_scrolled = False
        return self._page.opening(height)


class PageCanvas(Widget):
    """The visible lines of the card's page."""

    def __init__(self, page: PageView) -> None:
        super().__init__()
        self._page = page

    def render(self) -> Text:
        """The visible lines."""
        return LINE_BREAK.join(self._page.lines())

    def on_resize(self, event: events.Resize) -> None:
        """Width and height decide the page and the window; draw it again."""
        self._page.resize(Area(event.size.width, event.size.height))
        self.refresh()
