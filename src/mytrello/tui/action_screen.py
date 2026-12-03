"""What board and card view share: keys run actions, the co-pilot sees every key."""

from collections.abc import Sequence

from textual import events
from textual.screen import Screen

from mytrello.domain.errors import MytrelloError
from mytrello.tui.actions import TuiAction
from mytrello.tui.activity import handle_human_key, show_activity
from mytrello.tui.context import CopilotSide, ScreenContext

ACTION_GROUP = "action"


class ActionScreen(Screen[None]):
    """Template Method: a key goes to the co-pilot, then the view, then an action.

    Subclasses move or scroll in `_moved` and redraw in `_refresh_view`; they
    set `_action_context` once they are built.
    """

    _action_context: ScreenContext

    def __init__(self, actions: Sequence[TuiAction], copilot: CopilotSide) -> None:
        super().__init__()
        self._actions = tuple(actions)
        self._copilot = copilot
        self._active_action = ""
        self._keys = {
            action.info.shortcut: action for action in actions if action.info.shortcut
        }

    @property
    def actions(self) -> tuple[TuiAction, ...]:
        """All actions of the view."""
        return self._actions

    def on_key(self, event: events.Key) -> None:
        """Interrupt the AI, then move, scroll, or run the action of the key."""
        if self._took_copilot_key(event):
            return
        if self._moved(event.key):
            event.stop()
            return
        action = self._keys.get(event.key)
        if action is None:
            return
        event.stop()
        self.run_worker(self._perform(action), group=ACTION_GROUP)

    def _moved(self, _key: str) -> bool:
        """Hook: navigation keys of the view; returns whether the key moved it."""
        return False

    def _refresh_view(self) -> None:
        """Hook: redraw the view."""

    def _editor(self) -> str:
        """The action whose overlay is open, for the `editor` header (07 §7.3)."""
        if not self._active_action or self.app.screen is self:
            return ""
        return self._active_action

    def _took_copilot_key(self, event: events.Key) -> bool:
        if not handle_human_key(self._copilot, event.key):
            show_activity(self, self._copilot)
            return False
        event.stop()
        self._refresh_view()
        return True

    async def _perform(self, action: TuiAction) -> None:
        self._active_action = action.info.name
        try:
            await action.run(self._action_context)
        except MytrelloError as error:
            self._action_context.prompts.tell(str(error))
        finally:
            self._active_action = ""
        self._refresh_view()
