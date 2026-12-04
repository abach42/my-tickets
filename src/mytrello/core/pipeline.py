"""The write pipeline every write goes through (09 §9.1, Template Method)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol, final, override

from mytrello.core.cards import CardRepository
from mytrello.core.events import WriteEvent, WriteNotifier
from mytrello.core.repository import BoardRepository
from mytrello.domain.actor import Actor
from mytrello.domain.card_id import IdGenerator
from mytrello.domain.checks import Check
from mytrello.domain.errors import NotAllowedError
from mytrello.domain.timestamp import Clock
from mytrello.storage.changeset import Changeset


class Mode(StrEnum):
    """Why a command runs: directly, as a proposal check, or as an accepted proposal."""

    RUN = "run"
    PROPOSE = "propose"
    APPROVED = "approved"


@dataclass(frozen=True)
class Target:
    """What a command works on: the card and the lane named in its arguments."""

    card: str = ""
    lane: str = ""


@dataclass(frozen=True)
class Invocation:
    """Who runs which registry command, on what, and which actors it allows.

    `is_answer` marks commands that answer the human's AI tasks; lane autonomy
    never blocks them (07 §7.5).
    """

    actor: Actor
    command: str
    allowed: frozenset[Actor]
    target: Target = Target()
    mode: Mode = Mode.RUN
    is_answer: bool = False


class ActorCheck(Check[Invocation]):
    """Chain of Responsibility: the actor must be allowed to run the command."""

    @override
    def _verify(self, subject: Invocation) -> None:
        if subject.actor in subject.allowed:
            return
        message = f"{subject.command} is not allowed for actor {subject.actor}"
        raise NotAllowedError(message)


class Snapshotter(Protocol):
    """Memento caretaker hook: records state around a write (AI undo, 07 §7.6)."""

    def snapshot(self, invocation: Invocation, changes: Changeset) -> None:
        """Record what the staged changes are about to overwrite."""
        ...

    def seal(self, invocation: Invocation, changes: Changeset) -> None:
        """Record what the changes wrote, once they are on disk."""
        ...


class NoSnapshots(Snapshotter):
    """Snapshotter that records nothing."""

    @override
    def snapshot(self, invocation: Invocation, changes: Changeset) -> None:
        return

    @override
    def seal(self, invocation: Invocation, changes: Changeset) -> None:
        return


class Snapshotters(Snapshotter):
    """Composite: several snapshotters (AI undo store, trash) behind one."""

    def __init__(self, members: Sequence[Snapshotter]) -> None:
        self._members = tuple(members)

    @override
    def snapshot(self, invocation: Invocation, changes: Changeset) -> None:
        for member in self._members:
            member.snapshot(invocation, changes)

    @override
    def seal(self, invocation: Invocation, changes: Changeset) -> None:
        for member in self._members:
            member.seal(invocation, changes)


@dataclass(frozen=True)
class Problem:
    """One finding of `check`: where and what."""

    location: str
    message: str


class ProblemReport(Protocol):
    """Output port of `check`; each surface provides its own (CLI text, TUI list)."""

    def show(self, problems: Sequence[Problem]) -> None:
        """Present the problems found."""
        ...


class FileOpener(Protocol):
    """Output port of *Open file*: hands a file to the default application."""

    def open(self, path: Path) -> None:
        """Open the file."""
        ...


@dataclass(frozen=True)
class Services:
    """Everything a command needs; wired once in the composition root."""

    board: BoardRepository
    cards: CardRepository
    clock: Clock
    ids: IdGenerator
    checks: Check[Invocation]
    snapshots: Snapshotter
    notifier: WriteNotifier
    report: ProblemReport
    opener: FileOpener


@dataclass(frozen=True)
class WriteContext:
    """What `apply` works with: the invocation, the services and the staged changes."""

    invocation: Invocation
    services: Services
    changes: Changeset


class Command(Protocol):
    """Command: one operation of the registry, executed by any surface."""

    def execute(self, invocation: Invocation, services: Services) -> None:
        """Run the operation for the invoking actor."""
        ...

    def rehearse(self, invocation: Invocation, services: Services) -> Changeset:
        """Check and stage the operation without writing; raises if it fails."""
        ...


class WriteCommand(ABC, Command):
    """Template Method: validate, authorise, apply, snapshot, persist, seal, notify.

    `apply` only stages changes in a Changeset; the snapshot is therefore taken
    after staging but before anything on disk changes (decision D-38). The seal
    records what was written, so undo can tell later edits apart (D-53).
    """

    @final
    @override
    def execute(self, invocation: Invocation, services: Services) -> None:
        changes = self.rehearse(invocation, services)
        services.snapshots.snapshot(invocation, changes)
        changes.persist(services.board.store)
        services.snapshots.seal(invocation, changes)
        event = WriteEvent(
            invocation.actor,
            invocation.command,
            changes.summary,
            changes.move,
            changes.comment,
        )
        services.notifier.publish(event)

    @final
    @override
    def rehearse(self, invocation: Invocation, services: Services) -> Changeset:
        self._validate()
        services.checks.check(invocation)
        changes = Changeset()
        self._apply(WriteContext(invocation, services, changes))
        return changes

    def _validate(self) -> None:
        """Hook: check the arguments before anything is read; default accepts all."""
        return

    @abstractmethod
    def _apply(self, context: WriteContext) -> None: ...
