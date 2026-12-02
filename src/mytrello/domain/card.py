"""The card as read from disk (02 §2.1)."""

from dataclasses import dataclass
from pathlib import Path

from mytrello.domain.card_id import CardId
from mytrello.domain.errors import FileProblem
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import TaskState, Worklog


@dataclass(frozen=True)
class Card:
    """Immutable snapshot of one card file; `error` is set if the file is broken."""

    title: str
    lane: str
    path: Path
    id: CardId | None = None
    rank: int | None = None
    labels: tuple[str, ...] = ()
    is_urgent: bool = False
    created: Timestamp | None = None
    updated: Timestamp | None = None
    description: str = ""
    worklog: Worklog = Worklog()
    error: FileProblem | None = None

    @property
    def open_tasks(self) -> int:
        """Number of AI tasks waiting for the AI (`ai:<n>`)."""
        return self.worklog.count_in(TaskState.OPEN)

    @property
    def questions(self) -> int:
        """Number of AI questions waiting for the human (`?<n>`)."""
        return self.worklog.count_in(TaskState.QUESTION)

    @property
    def is_broken(self) -> bool:
        """Whether the file could not be read; broken cards are never written."""
        return self.error is not None
