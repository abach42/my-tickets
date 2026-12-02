"""`mt help`: all commands in one screen, or one command in detail (06 §6.1)."""

import argparse
from collections.abc import Sequence
from typing import override

from mytrello.cli.arguments import CliArgument, Positional
from mytrello.cli.command import CliCommand
from mytrello.cli.session import Session
from mytrello.domain.errors import NotFoundError

TOPIC = "topic"
HEADER = (
    "mt [--board <path>] [--ai] <command> ...  "
    "# --ai or MT_ACTOR=ai writes as the AI; mt help <command> for details"
)


class HelpCommand(CliCommand):
    """Command: lists all subcommands, or explains one."""

    def __init__(self, others: Sequence[CliCommand]) -> None:
        self._others = tuple(others)

    @property
    @override
    def name(self) -> str:
        return "help"

    @property
    @override
    def summary(self) -> str:
        return "All commands, or one command in detail."

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        return (Positional(TOPIC, "command name", is_required=False),)

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        topic = getattr(namespace, TOPIC, None)
        if topic is None:
            session.console.write(self.overview())
            return
        session.console.write(self.explain(topic))

    def overview(self) -> list[str]:
        """One line per command."""
        commands = (*self._others, self)
        return [HEADER, *(f"{cmd.usage()}  # {cmd.summary}" for cmd in commands)]

    def explain(self, topic: str) -> list[str]:
        """Usage, summary and details of one command."""
        matches = [cmd for cmd in (*self._others, self) if cmd.name == topic.lower()]
        if not matches:
            raise NotFoundError(f"unknown command {topic!r}; see mt help")
        command = matches[0]
        return [command.usage(), command.summary, *command.details()]
