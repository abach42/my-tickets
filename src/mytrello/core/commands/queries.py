"""Commands that do not write: *Check board*, *Open file*."""

from dataclasses import dataclass
from typing import override

from mytrello.core.inspection import BoardInspector
from mytrello.core.pipeline import Command, Invocation, Services
from mytrello.storage.changeset import Changeset


class Query(Command):
    """Command that only reads; rehearsing it checks the actor and stages nothing."""

    @override
    def rehearse(self, invocation: Invocation, services: Services) -> Changeset:
        services.checks.check(invocation)
        return Changeset()


@dataclass(frozen=True)
class CheckBoard(Query):
    """Command: reports unparsable files, nested directories, duplicates, labels."""

    @override
    def execute(self, invocation: Invocation, services: Services) -> None:
        services.checks.check(invocation)
        services.report.show(BoardInspector(services).problems())


@dataclass(frozen=True)
class OpenCardFile(Query):
    """Command: opens the card's YAML file in the default application (repairs)."""

    card: str

    @override
    def execute(self, invocation: Invocation, services: Services) -> None:
        services.checks.check(invocation)
        services.opener.open(services.cards.card(self.card).path)
