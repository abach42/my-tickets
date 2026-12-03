"""Liveness of a TUI session: pid, start, heartbeat, pause (07 §7.2)."""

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


class SystemTicker(Ticker):
    """The machine's local clock."""

    @override
    def now(self) -> datetime:
        return datetime.now().replace(microsecond=0)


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


def format_moment(moment: datetime) -> str:
    """A moment as `YYYY-MM-DD HH:MM:SS`."""
    return moment.strftime(MOMENT_FORMAT)


def parse_moment(text: str) -> datetime:
    """A moment written by `format_moment`."""
    return datetime.strptime(text, MOMENT_FORMAT)
