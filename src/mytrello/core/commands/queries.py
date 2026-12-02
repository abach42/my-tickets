"""Commands that do not write: *Check board*, *Open file*."""

from dataclasses import dataclass
from typing import override

from mytrello.core.inspection import BoardInspector
from mytrello.core.pipeline import Command, Invocation, Services


@dataclass(frozen=True)
class CheckBoard(Command):
    """Command: reports unparsable files, nested directories, duplicates, labels."""

    @override
    def execute(self, invocation: Invocation, services: Services) -> None:
        services.checks.check(invocation)
        services.report.show(BoardInspector(services).problems())


@dataclass(frozen=True)
class OpenCardFile(Command):
    """Command: opens the card's YAML file in the default application (repairs)."""

    card: str

    @override
    def execute(self, invocation: Invocation, services: Services) -> None:
        services.checks.check(invocation)
        services.opener.open(services.cards.card(self.card).path)
