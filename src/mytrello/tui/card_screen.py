"""The card view: the whole card on one scrollable page, commands below (05 §5.4)."""

from collections.abc import Sequence
from dataclasses import dataclass

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import Static

from mytrello.domain.card import Card
from mytrello.tui.action_screen import ActionScreen
from mytrello.tui.actions import TuiAction, ViewAction
from mytrello.tui.activity import (
    ACTIVITY_ID,
    activity_lines,
    show_activity,
)
from mytrello.tui.board_actions import PAIRS, in_order
from mytrello.tui.card_actions import BACK, PANEL_ORDER, with_scroll_hints
from mytrello.tui.card_controller import CardController
from mytrello.tui.context import (
    ActionContext,
    CopilotSide,
    Prompts,
    ScreenContext,
    UndoAccess,
)
from mytrello.tui.controller import BoardController
from mytrello.tui.page_view import SCROLLS, PageCanvas, PageView
from mytrello.tui.panel import offered_actions, panel_entries, render_panel
from mytrello.tui.screen_text import ScreenPublisher, screen_text
from mytrello.tui.snapshot import card_key
from mytrello.tui.watcher import ChangeSource

PANEL_ID = "panel"
LINE_BREAK = Text("\n")


@dataclass(frozen=True)
class CardViewParts:
    """What every card view shares: its actions, the prompts, the file watcher."""

    actions: Sequence[TuiAction]
    prompts: Prompts
    changes: ChangeSource
    publisher: ScreenPublisher
    copilot: CopilotSide
    undo: UndoAccess


class CardScreen(ActionScreen):
    """Card view: keys run actions, arrows and PgUp/PgDn/Home/End scroll.

    Implements `Navigation` structurally (Textual's metaclass rules out the base).
    """

    def __init__(self, controller: CardController, parts: CardViewParts) -> None:
        actions = [*parts.actions, ViewAction(BACK, self._back)]
        super().__init__(in_order(actions, PANEL_ORDER), parts.copilot)
        self._controller = controller
        self._parts = parts
        self._page = PageView(controller)
        self._width = 0
        self._action_context = _context(self, controller, parts)

    def compose(self) -> ComposeResult:
        """Page and command panel."""
        yield PageCanvas(self._page)
        yield Static(id=ACTIVITY_ID)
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
        lines = [
            *self._page.lines(),
            *activity_lines(self._copilot),
            *self._panel(),
        ]
        return screen_text(self._controller.focus(self._editor()), lines)

    def _moved(self, key: str) -> bool:
        scroll = SCROLLS.get(key)
        if scroll is None:
            return False
        self._page.scroll(scroll)
        self.query_one(PageCanvas).refresh()
        return True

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

    def _panel(self) -> list[Text]:
        offered = offered_actions(self._actions, self._controller)
        entries = with_scroll_hints(panel_entries(offered, PAIRS))
        return render_panel(entries, self._width)

    def _show_panel(self) -> None:
        self.query_one(f"#{PANEL_ID}", Static).update(LINE_BREAK.join(self._panel()))
        show_activity(self, self._copilot)

    def _refresh_view(self) -> None:
        if not self._controller.is_open():
            self._leave()
            return
        self._page.rebuild()
        self.query_one(PageCanvas).refresh()
        self._show_panel()


def _context(
    screen: CardScreen, controller: CardController, parts: CardViewParts
) -> ScreenContext:
    actions = screen.actions
    return ScreenContext(
        parts.prompts,
        controller,
        screen,
        actions,
        controller,
        parts.copilot,
        parts.undo,
    )


class CardScreens:
    """Factory Method: the card view of a card, on the board view's model."""

    def __init__(self, board: BoardController, parts: CardViewParts) -> None:
        self._board = board
        self._parts = parts

    def open(self, card: Card) -> Screen[None]:
        """A new card view showing the card."""
        return CardScreen(CardController(self._board, card_key(card)), self._parts)
