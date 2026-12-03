"""The core API for CLI and TUI (Facade)."""

from dataclasses import replace
from pathlib import Path

from mytrello.core.events import WriteListener
from mytrello.core.inspection import BoardInspector
from mytrello.core.pipeline import Command, Invocation, Mode, Problem, Services, Target
from mytrello.core.registry import Arguments, CommandRegistry, CommandSpec
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.errors import InvalidValueError, NoChangeError
from mytrello.domain.lane import Lane
from mytrello.domain.settings import BoardSettings
from mytrello.storage.changeset import Changeset


class Board:
    """Facade: one board; surfaces never touch files or commands directly."""

    def __init__(self, services: Services, registry: CommandRegistry) -> None:
        self._services = services
        self._registry = registry

    @property
    def root(self) -> Path:
        """Board root directory."""
        return self._services.board.layout.root

    @property
    def registry(self) -> CommandRegistry:
        """All commands, for generating panels, command line and CLI."""
        return self._registry

    def run(self, name: str, arguments: Arguments, actor: Actor) -> None:
        """Run a registry command as the given actor; every write goes through here."""
        command, invocation = self._prepared(name, arguments, actor)
        command.execute(invocation, self._services)

    def approve(self, name: str, arguments: Arguments) -> None:
        """Run a proposal of the AI the human accepted: written by `ai`, any lane."""
        command, invocation = self._prepared(name, arguments, Actor.AI)
        command.execute(replace(invocation, mode=Mode.APPROVED), self._services)

    def try_out(self, name: str, arguments: Arguments, mode: Mode) -> None:
        """Check a command of the AI without writing anything.

        Raises if it could not run, or if it would change nothing.
        """
        changes = self._rehearsed(name, arguments, mode)
        if changes.operations:
            return
        raise NoChangeError(f"{name} would change nothing: {changes.summary}")

    def rehearse(self, name: str, arguments: Arguments) -> None:
        """Check a direct command of the AI without writing; raises if it fails."""
        self._rehearsed(name, arguments, Mode.RUN)

    def subscribe(self, listener: WriteListener) -> None:
        """Be told about every completed write."""
        self._services.notifier.subscribe(listener)

    def settings(self) -> BoardSettings:
        """Board settings."""
        return self._services.board.settings()

    def lanes(self) -> list[Lane]:
        """Lanes in display order."""
        return self._services.board.lanes()

    def lane(self, reference: str) -> Lane:
        """The lane with the given display or directory name."""
        return self._services.board.lane(reference)

    def cards(self, lane: Lane) -> list[Card]:
        """Cards of a lane in display order."""
        return self._services.cards.cards(lane)

    def card(self, reference: str) -> Card:
        """The card with the given id or exact title."""
        return self._services.cards.card(reference)

    def card_text(self, reference: str, tail: int | None = None) -> str:
        """The card file as YAML with `lane` and `title` on top; broken files raise.

        With `tail`, the worklog is limited to its last `tail` entries.
        """
        if tail is not None and tail < 0:
            raise InvalidValueError(f"tail must not be negative, found {tail}")
        card = self.card(reference)
        excerpt = self._services.cards.document(card).excerpt(card, tail)
        return self._services.board.store.render(excerpt)

    def problems(self) -> list[Problem]:
        """Everything `check` reports."""
        return BoardInspector(self._services).problems()

    def _rehearsed(self, name: str, arguments: Arguments, mode: Mode) -> Changeset:
        command, invocation = self._prepared(name, arguments, Actor.AI)
        return command.rehearse(replace(invocation, mode=mode), self._services)

    def _prepared(
        self, name: str, arguments: Arguments, actor: Actor
    ) -> tuple[Command, Invocation]:
        spec = self._registry.spec(name)
        return spec.build(arguments), _invocation(spec, arguments, actor)


def _invocation(spec: CommandSpec, arguments: Arguments, actor: Actor) -> Invocation:
    target = Target(arguments.optional_text("card"), arguments.optional_text("lane"))
    return Invocation(actor, spec.name, spec.actors, target, is_answer=spec.is_answer)
