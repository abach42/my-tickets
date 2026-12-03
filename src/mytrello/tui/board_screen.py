"""The board view screen: lanes, status line, command panel (05 §5.3)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Static

from mytrello.domain.card import Card
from mytrello.domain.errors import MytrelloError
from mytrello.tui.actions import TuiAction
from mytrello.tui.board_actions import PAIRS
from mytrello.tui.board_render import Area
from mytrello.tui.context import Prompts, ScreenContext
from mytrello.tui.controller import BoardController, Move
from mytrello.tui.panel import offered_actions, panel_entries, render_panel
from mytrello.tui.screen_text import ScreenPublisher, screen_text
from mytrello.tui.snapshot import BoardSnapshot, card_reference
from mytrello.tui.view_state import ViewState, step_card, step_lane

ACTION_GROUP = "action"
STATUS_ID = "status"
PANEL_ID = "panel"
LINE_BREAK = Text("\n")


def _lane_step(delta: int) -> Move:
    return lambda state, snapshot: step_lane(state, snapshot, delta)


def _card_step(delta: int) -> Move:
    return lambda state, snapshot: step_card(state, snapshot, delta)


NAVIGATION: dict[str, Move] = {
    "left": _lane_step(-1),
    "right": _lane_step(1),
    "up": _card_step(-1),
    "down": _card_step(1),
}


class BoardCanvas(Widget):
    """The lanes, drawn from the controller's pure rendering."""

    def __init__(self, controller: BoardController) -> None:
        super().__init__()
        self._controller = controller

    def render(self) -> Text:
        """The board lines."""
        return LINE_BREAK.join(self._controller.board_lines())

    def on_resize(self, event: events.Resize) -> None:
        """Lane widths and scrolling depend on the size."""
        self._controller.resize(Area(event.size.width, event.size.height))


class CardViews(Protocol):
    """Factory of card views."""

    def open(self, card: Card) -> Screen[None]:
        """A new card view showing the card."""
        ...


@dataclass(frozen=True)
class BoardViewParts:
    """What the board view needs besides its model and actions."""

    prompts: Prompts
    card_views: CardViews
    publisher: ScreenPublisher


class BoardScreen(Screen[None]):
    """Board view: keys run actions; arrows move the selection.

    Implements `Navigation` structurally (Textual's metaclass rules out the base).
    """

    def __init__(
        self,
        controller: BoardController,
        actions: Sequence[TuiAction],
        parts: BoardViewParts,
    ) -> None:
        super().__init__()
        self._controller = controller
        self._card_views = parts.card_views
        self._publisher = parts.publisher
        self._active_action = ""
        self._width = 0
        self._actions = tuple(actions)
        self._keys = {
            action.info.shortcut: action for action in actions if action.info.shortcut
        }
        self._action_context = ScreenContext(
            parts.prompts, controller, self, self._actions, controller
        )

    def compose(self) -> ComposeResult:
        """Board, status line, command panel."""
        yield BoardCanvas(self._controller)
        yield Static(id=STATUS_ID)
        yield Static(id=PANEL_ID)

    def on_board_changed(self) -> None:
        """Files changed on disk."""
        self.reload()

    def on_mount(self) -> None:
        """Show the status line right away; the AI reads this view."""
        self._publisher.show(self)
        self._refresh_view()

    def on_screen_resume(self) -> None:
        """Back from the card view or an overlay: show the current files."""
        self._publisher.show(self)
        self.reload()

    def on_resize(self, event: events.Resize) -> None:
        """The panel adapts its columns to the width."""
        self._width = event.size.width
        self._refresh_view()

    def screen_text(self) -> str:
        """The board view as `screen.txt` (07 §7.3)."""
        editor = ""
        if self._active_action and self.app.screen is not self:
            editor = self._active_action
        controller = self._controller
        lines = [*controller.board_lines(), controller.status(), *self._panel()]
        return screen_text(controller.focus(editor), lines)

    def on_key(self, event: events.Key) -> None:
        """Run the action of the key, or move the selection."""
        move = NAVIGATION.get(event.key)
        if move is not None:
            event.stop()
            self._controller.navigate(move)
            self._refresh_view()
            return
        action = self._keys.get(event.key)
        if action is None:
            return
        event.stop()
        self.run_worker(self._perform(action), group=ACTION_GROUP)

    def follow(self, reference: str) -> None:
        """Select the card with the id, wherever it is shown now."""
        self._controller.follow(reference)
        self._refresh_view()

    def show_card(self, card: Card) -> None:
        """Select the card if it is shown, otherwise open it."""
        if not self._controller.is_shown(card):
            self.open_card(card)
            return
        self.follow(card_reference(card))

    def open_card(self, card: Card) -> None:
        """Open the card view."""
        self.app.push_screen(self._card_views.open(card))

    def filter_by(self, label: str | None) -> None:
        """Show only cards with the label; None shows all."""
        self._controller.filter_by(label)
        self._refresh_view()

    def reload(self) -> None:
        """Read the board from disk again."""
        self._controller.reload()
        self._refresh_view()

    def quit(self) -> None:
        """Leave the TUI."""
        self.app.exit()

    @property
    def snapshot(self) -> BoardSnapshot:
        """What the board view shows (for tests and phase 5)."""
        return self._controller.snapshot

    @property
    def state(self) -> ViewState:
        """The view state (for tests and phase 5)."""
        return self._controller.state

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
        return render_panel(panel_entries(offered, PAIRS), self._width)

    def _refresh_view(self) -> None:
        self.query_one(BoardCanvas).refresh()
        self.query_one(f"#{STATUS_ID}", Static).update(self._controller.status())
        self.query_one(f"#{PANEL_ID}", Static).update(LINE_BREAK.join(self._panel()))
