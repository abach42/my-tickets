"""Observer: listeners are told about every completed write."""

from dataclasses import dataclass
from typing import Protocol

from mytrello.domain.actor import Actor
from mytrello.domain.hooks import AiComment, CardMove


@dataclass(frozen=True)
class WriteEvent:
    """A completed write: actor, command, summary, a card move or AI comment if any."""

    actor: Actor
    command: str
    summary: str
    move: CardMove | None = None
    comment: AiComment | None = None


class WriteListener(Protocol):
    """Observer: reacts to completed writes (CLI confirmation, TUI reload, session)."""

    def on_write(self, event: WriteEvent) -> None:
        """Handle a completed write."""
        ...


class WriteNotifier:
    """Observer subject: publishes write events to all subscribed listeners."""

    def __init__(self) -> None:
        self._listeners: list[WriteListener] = []

    def subscribe(self, listener: WriteListener) -> None:
        """Register a listener."""
        self._listeners.append(listener)

    def publish(self, event: WriteEvent) -> None:
        """Tell every listener about the event."""
        for listener in self._listeners:
            listener.on_write(event)
