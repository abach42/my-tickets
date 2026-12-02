"""Observer: listeners are told about every completed write."""

from dataclasses import dataclass
from typing import Protocol

from mytrello.domain.actor import Actor


@dataclass(frozen=True)
class WriteEvent:
    """A completed write: who ran which command, and the one-line summary."""

    actor: Actor
    command: str
    summary: str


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
