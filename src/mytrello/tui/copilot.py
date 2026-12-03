"""The human's side of the co-pilot: summon, pause, interrupt, messages (07 §7.7)."""

from dataclasses import dataclass

from mytrello.domain.timestamp import Clock
from mytrello.session.bridge import SessionBridge
from mytrello.session.request import Message
from mytrello.tui.action_player import ActionPlayer
from mytrello.tui.context import Prompts
from mytrello.tui.presence import AiPresence
from mytrello.tui.screen_text import ScreenPublisher

PAUSED = "AI paused · AI: Resume or ? to continue"
RESUMED = "AI resumed"
MESSAGE_TITLE = "AI"
ELLIPSIS = " …"


@dataclass(frozen=True)
class CopilotParts:
    """What the human's side of the co-pilot works with."""

    bridge: SessionBridge
    player: ActionPlayer
    presence: AiPresence
    publisher: ScreenPublisher
    clock: Clock


class TuiCopilot:
    """Mediator client on the TUI side: asks the AI, pauses and resumes it.

    Observer of the board watcher: new `mt say` messages go to the activity
    line; multi-line ones also open an overlay.
    """

    def __init__(self, parts: CopilotParts, prompts: Prompts) -> None:
        self._parts = parts
        self._prompts = prompts
        self._said = len(parts.bridge.summons.messages())

    @property
    def presence(self) -> AiPresence:
        """AI cursor and activity line."""
        return self._parts.presence

    @property
    def activity(self) -> str:
        """The activity line; empty when there is nothing to show."""
        return self._parts.presence.activity

    def cursor(self) -> str:
        """Key of the card under the AI cursor; empty once it has faded."""
        return self._parts.presence.cursor()

    def clear_activity(self) -> None:
        """Esc: the activity line goes away."""
        self._parts.presence.clear()

    def announce(self, line: str) -> None:
        """Put a line in the activity line."""
        self._parts.presence.say(line)

    def screen(self) -> str:
        """The screen as the AI sees it now."""
        view = self._parts.publisher.view
        if view is None:
            return ""
        return view.screen_text()

    def ask(self, text: str, screen: str) -> None:
        """`?`: a request about the screen; it also ends a pause."""
        bridge = self._parts.bridge
        bridge.summons.ask(text, screen, self._parts.clock.now())
        bridge.resume()
        self._parts.presence.say(f"Asked AI: {text}")

    def resume(self) -> None:
        """*AI: Resume*: `mt act` works again."""
        self._parts.bridge.resume()
        self._parts.presence.say(RESUMED)

    def interrupt(self) -> None:
        """A key of the human while actions are queued cancels them and pauses."""
        if not self._parts.player.has_work():
            return
        self._parts.player.cancel()
        self._parts.bridge.pause()
        self._parts.presence.say(PAUSED)

    def on_board_changed(self) -> None:
        """Show what the AI said since the last change."""
        messages = self._parts.bridge.summons.messages()
        new = messages[self._said :]
        self._said = len(messages)
        for message in new:
            self._show(message)

    def _show(self, message: Message) -> None:
        lines = message.text.splitlines() or [""]
        if len(lines) == 1:
            self._parts.presence.say(f"AI: {lines[0]}")
            return
        self._parts.presence.say(f"AI: {lines[0]}{ELLIPSIS}")
        self._prompts.show(MESSAGE_TITLE, lines)
