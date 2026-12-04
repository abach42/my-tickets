"""Worklog entries: notes, *Ask AI*, AI replies and AI task states (03)."""

from dataclasses import dataclass
from typing import override

from mytrello.core.commands.rules import ensure_text
from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager
from mytrello.domain.entries import (
    REPLY_STATES,
    EntryDraft,
    NoteFactory,
    ReplyFactory,
    ReplyOutcome,
    plan_ask,
)
from mytrello.domain.hooks import AiComment
from mytrello.domain.worklog import TaskState


@dataclass(frozen=True)
class AddNote(WriteCommand):
    """Command: appends a `note` entry written by the invoking actor."""

    card: str
    text: str

    @override
    def _validate(self) -> None:
        ensure_text(self.text, "note")

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        draft = EntryDraft(
            context.services.clock.now(), context.invocation.actor, self.text
        )
        entry = NoteFactory().create(card.worklog, draft)
        document.append_entry(entry)
        CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{card.id} note #{entry.no} added")


@dataclass(frozen=True)
class AskAi(WriteCommand):
    """Command: the one way to address the AI; links and closes (03 §3.3)."""

    card: str
    text: str

    @override
    def _validate(self) -> None:
        ensure_text(self.text, "AI task")

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        plan = plan_ask(card.worklog, context.services.clock.now(), self.text)
        for question in plan.answered_questions:
            document.set_task_state(question, TaskState.DONE)
        document.append_entry(plan.task)
        CardStager(context).stage(document, card, card.path)
        comment = AiComment(str(card.id), card.title, plan.task.no, plan.task.text)
        context.changes.record_comment(comment)
        context.changes.describe(f"{card.id} AI task #{plan.task.no} added")


@dataclass(frozen=True)
class ReplyContent:
    """Text of an AI answer and how it leaves the answered task."""

    text: str
    outcome: ReplyOutcome


@dataclass(frozen=True)
class Reply(WriteCommand):
    """Command: the AI answers an AI task and sets its state (03 §3.5)."""

    card: str
    no: int
    content: ReplyContent

    @override
    def _validate(self) -> None:
        ensure_text(self.content.text, "reply")

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        card.worklog.ai_task(self.no)
        now = context.services.clock.now()
        draft = EntryDraft(now, context.invocation.actor, self.content.text, self.no)
        entry = ReplyFactory().create(card.worklog, draft)
        state = REPLY_STATES[self.content.outcome]
        document.set_task_state(self.no, state)
        document.append_entry(entry)
        CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{card.id} reply #{entry.no} to #{self.no}, {state}")


@dataclass(frozen=True)
class SetTaskState(WriteCommand):
    """Command: sets the state of an AI task (close, reject, reopen, question)."""

    card: str
    no: int
    state: TaskState

    @override
    def _apply(self, context: WriteContext) -> None:
        card, document = context.services.cards.writable(self.card)
        card.worklog.ai_task(self.no)
        document.set_task_state(self.no, self.state)
        CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{card.id} AI task #{self.no} {self.state}")
