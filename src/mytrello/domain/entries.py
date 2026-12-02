"""Creation of worklog entries and the *Ask AI* logic (03 §3.3, §3.5)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from typing import final, override

from mytrello.domain.actor import Actor
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog


@dataclass(frozen=True)
class EntryDraft:
    """What the writer of an entry provides; number and type are added by a factory."""

    at: Timestamp
    by: Actor
    text: str
    re: int | None = None


class EntryFactory(ABC):
    """Factory Method: creates the next entry of a worklog; one subclass per type."""

    @final
    def create(self, worklog: Worklog, draft: EntryDraft) -> Entry:
        """Create the entry that will be appended to the given worklog."""
        return self._build(worklog.next_no(), draft)

    @abstractmethod
    def _build(self, no: int, draft: EntryDraft) -> Entry: ...


class NoteFactory(EntryFactory):
    """Creates `note` entries: documentation, not addressed to anyone."""

    @override
    def _build(self, no: int, draft: EntryDraft) -> Entry:
        return Entry(no, draft.at, draft.by, EntryType.NOTE, draft.text)


class AiTaskFactory(EntryFactory):
    """Creates `ai-task` entries in state `open`."""

    @override
    def _build(self, no: int, draft: EntryDraft) -> Entry:
        entry_type = EntryType.AI_TASK
        state = TaskState.OPEN
        return Entry(no, draft.at, draft.by, entry_type, draft.text, state, draft.re)


class ReplyFactory(EntryFactory):
    """Creates `reply` entries answering an AI task."""

    @override
    def _build(self, no: int, draft: EntryDraft) -> Entry:
        entry_type = EntryType.REPLY
        return Entry(no, draft.at, draft.by, entry_type, draft.text, re=draft.re)


@dataclass(frozen=True)
class AskPlan:
    """Result of *Ask AI*: the new task and the questions it answers."""

    task: Entry
    answered_questions: tuple[int, ...]


def plan_ask(worklog: Worklog, at: Timestamp, text: str) -> AskPlan:
    """Apply the *Ask AI* rules: link to the latest reply, close open questions."""
    latest = worklog.latest_reply()
    re = None
    if latest is not None:
        re = latest.no
    draft = EntryDraft(at, Actor.HUMAN, text, re)
    task = AiTaskFactory().create(worklog, draft)
    questions = tuple(entry.no for entry in worklog.tasks_in(TaskState.QUESTION))
    return AskPlan(task, questions)


class ReplyOutcome(StrEnum):
    """How an AI answer leaves the answered task (03 §3.5)."""

    CLOSE = "close"
    REJECT = "reject"
    ASK = "ask"


REPLY_STATES = {
    ReplyOutcome.CLOSE: TaskState.DONE,
    ReplyOutcome.REJECT: TaskState.REJECTED,
    ReplyOutcome.ASK: TaskState.QUESTION,
}
