"""The human's side of the co-pilot: pause, interrupt, messages (07 §7.6, §7.7)."""

from dataclasses import dataclass
from typing import override

from mytrello.core.events import WriteEvent, WriteListener
from mytrello.session.bridge import SessionBridge
from mytrello.session.message import Message
from mytrello.tui.action_player import ActionPlayer
from mytrello.tui.context import Prompts
from mytrello.tui.presence import AiPresence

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


class TuiCopilot(WriteListener):
    """Mediator client on the TUI side: pauses and resumes the AI.

    Observer of the board watcher: new `mt say` messages go to the activity
    line; multi-line ones also open an overlay. Observer of the board's writes:
    a comment to the AI ends a pause.
    """

    def __init__(self, parts: CopilotParts, prompts: Prompts) -> None:
        self._parts = parts
        self._prompts = prompts
        self._said = len(parts.bridge.messages.all())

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

    @override
    def on_write(self, event: WriteEvent) -> None:
        """A comment to the AI ends a pause, so the AI can act on it."""
        if event.comment is None:
            return
        if not self._parts.bridge.is_paused():
            return
        self.resume()

    def on_board_changed(self) -> None:
        """Show what the AI said since the last change."""
        messages = self._parts.bridge.messages.all()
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
