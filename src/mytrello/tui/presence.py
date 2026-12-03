"""Where the AI shows up in the TUI: its cursor and the activity line (07 §7.6)."""

import time
from typing import Protocol, override

CURSOR_FADES_AFTER = 30.0


class Stopwatch(Protocol):
    """Monotonic seconds; injected so tests control the time."""

    def seconds(self) -> float:
        """Seconds since an arbitrary fixed point."""
        ...


class MonotonicStopwatch(Stopwatch):
    """The machine's monotonic clock."""

    @override
    def seconds(self) -> float:
        return time.monotonic()


class AiPresence:
    """The AI cursor `◆` and the activity line, shared by board and card view.

    The cursor stands on the card the AI last acted on or proposed for and
    fades after 30 s without AI activity.
    """

    def __init__(self, stopwatch: Stopwatch) -> None:
        self._stopwatch = stopwatch
        self._card = ""
        self._since = 0.0
        self._activity = ""

    @property
    def activity(self) -> str:
        """The activity line; empty when there is nothing to show."""
        return self._activity

    def cursor(self) -> str:
        """Key of the card under the AI cursor; empty once it has faded."""
        if self._stopwatch.seconds() - self._since > CURSOR_FADES_AFTER:
            return ""
        return self._card

    def point_at(self, card: str) -> None:
        """The AI works on the card now."""
        self._card = card
        self._since = self._stopwatch.seconds()

    def say(self, line: str) -> None:
        """Show a line in the activity line."""
        self._activity = line

    def clear(self) -> None:
        """Esc: the activity line goes away."""
        self._activity = ""
