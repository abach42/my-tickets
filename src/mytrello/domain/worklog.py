"""Worklog entries and the worklog of a card (03 §3.1, §3.2)."""

from dataclasses import dataclass
from enum import StrEnum

from mytrello.domain.actor import Actor
from mytrello.domain.errors import NotAllowedError, NotFoundError
from mytrello.domain.timestamp import Timestamp


class EntryType(StrEnum):
    """Kind of a worklog entry."""

    NOTE = "note"
    AI_TASK = "ai-task"
    REPLY = "reply"


class TaskState(StrEnum):
    """State of an AI task.

    State pattern deliberately not used: four states without behaviour of their own
    (09 §9.1, *Avoid when* of State), so an enum is enough.
    """

    OPEN = "open"
    QUESTION = "question"
    DONE = "done"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Entry:
    """One worklog entry; never rewritten except the state of an AI task."""

    no: int
    at: Timestamp
    by: Actor
    type: EntryType
    text: str
    state: TaskState | None = None
    re: int | None = None

    @property
    def is_ai_task(self) -> bool:
        """Whether this entry is addressed to the AI."""
        return self.type is EntryType.AI_TASK


@dataclass(frozen=True)
class Worklog:
    """Chronological, append-only list of entries of one card."""

    entries: tuple[Entry, ...] = ()

    def next_no(self) -> int:
        """Number of the next entry; numbers are never reused."""
        return max((entry.no for entry in self.entries), default=0) + 1

    def entry(self, no: int) -> Entry:
        """The entry with the given number."""
        matches = [entry for entry in self.entries if entry.no == no]
        if not matches:
            raise NotFoundError(f"worklog entry #{no} not found")
        return matches[0]

    def ai_task(self, no: int) -> Entry:
        """The AI task with the given number; other entry types are rejected."""
        found = self.entry(no)
        if not found.is_ai_task:
            raise NotAllowedError(f"worklog entry #{no} is not an AI task")
        return found

    def latest_reply(self) -> Entry | None:
        """The most recent AI answer, if any."""
        replies = [entry for entry in self.entries if entry.type is EntryType.REPLY]
        return max(replies, key=lambda entry: entry.no, default=None)

    def tasks_in(self, state: TaskState) -> tuple[Entry, ...]:
        """All AI tasks currently in the given state."""
        return tuple(entry for entry in self.entries if entry.state is state)

    def count_in(self, state: TaskState) -> int:
        """Number of AI tasks currently in the given state."""
        return len(self.tasks_in(state))
