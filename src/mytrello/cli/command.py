"""The subcommands of `mt` (Command)."""

import argparse
from abc import ABC, abstractmethod

from mytrello.cli.arguments import CliArgument
from mytrello.cli.session import Session


class CliCommand(ABC):
    """Command: one subcommand of `mt`, with its arguments and help."""

    @property
    @abstractmethod
    def name(self) -> str:
        """The subcommand word."""

    @property
    @abstractmethod
    def summary(self) -> str:
        """One line for `mt help`."""

    @property
    @abstractmethod
    def arguments(self) -> tuple[CliArgument, ...]:
        """Arguments in usage order."""

    @abstractmethod
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        """Carry out the subcommand with the parsed arguments."""

    def usage(self) -> str:
        """`mt <name> <arguments>`."""
        return " ".join(["mt", self.name, *(arg.usage() for arg in self.arguments)])

    def details(self) -> list[str]:
        """Lines of `mt help <name>` after usage and summary."""
        return [f"{argument.dest}: {argument.help}" for argument in self.arguments]
