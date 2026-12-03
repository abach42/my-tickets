"""Liveness of a TUI session: pid, start, heartbeat, pause (07 §7.2)."""

import time
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol, override

MOMENT_FORMAT = "%Y-%m-%d %H:%M:%S"
HEARTBEAT_SECONDS = 2.0
ALIVE_FOR = timedelta(seconds=10)


class Ticker(Protocol):
    """Source of the current moment to the second; injected so tests control it."""

    def now(self) -> datetime:
        """The current local moment."""
        ...

    def wait(self, seconds: float) -> None:
        """Let the time pass (the CLI waits for the TUI)."""
        ...


class SystemTicker(Ticker):
    """The machine's local clock."""

    @override
    def now(self) -> datetime:
        return datetime.now().replace(microsecond=0)

    @override
    def wait(self, seconds: float) -> None:
        time.sleep(seconds)


@dataclass(frozen=True)
class SessionInfo:
    """Content of `session.yaml`."""

    pid: int
    started: datetime
    heartbeat: datetime
    is_ai_paused: bool = False

    def is_alive(self, now: datetime) -> bool:
        """Whether the heartbeat is younger than 10 s."""
        return now - self.heartbeat < ALIVE_FOR

    def beating(self, now: datetime) -> "SessionInfo":
        """The info with a fresh heartbeat."""
        return replace(self, heartbeat=now)

    def pausing(self, is_paused: bool) -> "SessionInfo":
        """The info with the AI paused or resumed."""
        return replace(self, is_ai_paused=is_paused)


def format_moment(moment: datetime) -> str:
    """A moment as `YYYY-MM-DD HH:MM:SS`."""
    return moment.strftime(MOMENT_FORMAT)


def parse_moment(text: str) -> datetime:
    """A moment written by `format_moment`."""
    return datetime.strptime(text, MOMENT_FORMAT)
