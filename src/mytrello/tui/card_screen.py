"""The card view: the whole card on one scrollable page, commands below (05 §5.4)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Static

from mytrello.domain.card import Card
from mytrello.domain.errors import MytrelloError
from mytrello.tui.actions import TuiAction, ViewAction
from mytrello.tui.board_actions import PAIRS
from mytrello.tui.board_render import Area
from mytrello.tui.card_actions import BACK, with_scroll_hints
from mytrello.tui.card_controller import CardController
from mytrello.tui.card_page import CardPage, PageWindow, render_page
from mytrello.tui.context import ActionContext, Prompts, ScreenContext
from mytrello.tui.controller import BoardController
from mytrello.tui.ghosts import card_proposals, proposal_blocks
from mytrello.tui.panel import offered_actions, panel_entries, render_panel
from mytrello.tui.screen_text import ScreenPublisher, screen_text
from mytrello.tui.snapshot import card_key
from mytrello.tui.watcher import ChangeSource

ACTION_GROUP = "action"
PANEL_ID = "panel"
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
        """Width and height decide the page and the window."""
        self._page.resize(Area(event.size.width, event.size.height))


@dataclass(frozen=True)
class CardViewParts:
    """What every card view shares: its actions, the prompts, the file watcher."""

    actions: Sequence[TuiAction]
    prompts: Prompts
    changes: ChangeSource
    publisher: ScreenPublisher


class CardScreen(Screen[None]):
    """Card view: keys run actions, arrows and PgUp/PgDn/Home/End scroll.

    Implements `Navigation` structurally (Textual's metaclass rules out the base).
    """

    def __init__(self, controller: CardController, parts: CardViewParts) -> None:
        super().__init__()
        self._controller = controller
        self._parts = parts
        self._page = PageView(controller)
        self._active_action = ""
        self._width = 0
        self._actions = (*parts.actions, ViewAction(BACK, self._back))
        self._keys = {
            action.info.shortcut: action
            for action in self._actions
            if action.info.shortcut
        }
        self._action_context = ScreenContext(
            parts.prompts, controller, self, self._actions, controller
        )

    def compose(self) -> ComposeResult:
        """Page and command panel."""
        yield PageCanvas(self._page)
        yield Static(id=PANEL_ID)

    def on_mount(self) -> None:
        """Follow changes on disk while the card is shown; the AI reads this view."""
        self._parts.changes.subscribe(self)
        self._parts.publisher.show(self)

    def on_screen_resume(self) -> None:
        """Back from an overlay."""
        self._parts.publisher.show(self)

    def on_unmount(self) -> None:
        """Stop following changes."""
        self._parts.changes.unsubscribe(self)

    def on_board_changed(self) -> None:
        """Files changed on disk."""
        self.reload()

    def on_resize(self, event: events.Resize) -> None:
        """The panel adapts its columns to the width."""
        self._width = event.size.width
        self._show_panel()

    def screen_text(self) -> str:
        """The card view as `screen.txt` (07 §7.3)."""
        editor = ""
        if self._active_action and self.app.screen is not self:
            editor = self._active_action
        lines = [*self._page.lines(), *self._panel()]
        return screen_text(self._controller.focus(editor), lines)

    def on_key(self, event: events.Key) -> None:
        """Run the action of the key, or scroll."""
        scroll = SCROLLS.get(event.key)
        if scroll is not None:
            event.stop()
            self._page.scroll(scroll)
            self.query_one(PageCanvas).refresh()
            return
        action = self._keys.get(event.key)
        if action is None:
            return
        event.stop()
        self.run_worker(self._perform(action), group=ACTION_GROUP)

    def follow(self, _reference: str) -> None:
        """The card view always shows its card; only redraw."""
        self._refresh_view()

    def show_card(self, card: Card) -> None:
        """Show another card."""
        self.open_card(card)

    def open_card(self, card: Card) -> None:
        """Show another card."""
        self._controller.switch_to(card)
        self._refresh_view()

    def filter_by(self, label: str | None) -> None:
        """The card view shows one card; a label filter does not apply."""

    def reload(self) -> None:
        """Read the board from disk again."""
        self._controller.reload()
        self._refresh_view()

    def quit(self) -> None:
        """Leave the TUI."""
        self.app.exit()

    @property
    def page(self) -> PageView:
        """The page and its window (for tests and phase 5)."""
        return self._page

    async def _back(self, _context: ActionContext) -> None:
        self._leave()

    def _leave(self) -> None:
        if not self.is_current:
            return
        self.app.pop_screen()

    async def _perform(self, action: TuiAction) -> None:
        self._active_action = action.info.name
        try:
            await action.run(self._action_context)
        except MytrelloError as error:
            self._action_context.prompts.tell(str(error))
        finally:
            self._active_action = ""
        self._refresh_view()

    def _panel(self) -> list[Text]:
        offered = offered_actions(self._actions, self._controller)
        entries = with_scroll_hints(panel_entries(offered, PAIRS))
        return render_panel(entries, self._width)

    def _show_panel(self) -> None:
        self.query_one(f"#{PANEL_ID}", Static).update(LINE_BREAK.join(self._panel()))

    def _refresh_view(self) -> None:
        if not self._controller.is_open():
            self._leave()
            return
        self._page.rebuild()
        self.query_one(PageCanvas).refresh()
        self._show_panel()


class CardScreens:
    """Factory Method: the card view of a card, on the board view's model."""

    def __init__(self, board: BoardController, parts: CardViewParts) -> None:
        self._board = board
        self._parts = parts

    def open(self, card: Card) -> Screen[None]:
        """A new card view showing the card."""
        return CardScreen(CardController(self._board, card_key(card)), self._parts)
