"""The core API for CLI and TUI (Facade)."""

from pathlib import Path

from mytrello.core.events import WriteListener
from mytrello.core.inspection import BoardInspector
from mytrello.core.pipeline import Invocation, Problem, Services
from mytrello.core.registry import Arguments, CommandRegistry
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.errors import InvalidValueError
from mytrello.domain.lane import Lane
from mytrello.domain.settings import BoardSettings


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
        spec = self._registry.spec(name)
        invocation = Invocation(actor, spec.name, spec.actors)
        spec.build(arguments).execute(invocation, self._services)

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
