"""Co-pilot commands of `mt` (07 §7.8): `screen`, `propose`, `proposals`."""

import argparse
from collections.abc import Sequence
from typing import override

from mytrello.cli.arguments import CliArgument, Flag, Positional, Rest
from mytrello.cli.command import CliCommand
from mytrello.cli.parser import COMMAND, UsageError, build_parser
from mytrello.cli.registry_commands import registry_commands
from mytrello.cli.session import Session
from mytrello.core.board import Board
from mytrello.core.catalog import build_registry
from mytrello.core.pipeline import Mode
from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.domain.errors import NotAllowedError
from mytrello.session.proposal import CARD, ProposedCommand, pending
from mytrello.session.proposal_text import proposal_line

SCREEN_RULE = "----"
REASON_OPTION = "--reason"
NO_CARD = "-"
NOT_PROPOSABLE = frozenset({"init", "check"})


class CopilotCommand(CliCommand):
    """Command: a co-pilot subcommand with fixed name, summary and arguments."""

    def __init__(self, name: str, summary: str, *arguments: CliArgument) -> None:
        self._name = name
        self._summary = summary
        self._arguments = arguments

    @property
    @override
    def name(self) -> str:
        return self._name

    @property
    @override
    def summary(self) -> str:
        return self._summary

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        return self._arguments


class ScreenCommand(CopilotCommand):
    """Command: prints what the TUI shows, with the focus header (07 §7.3)."""

    def __init__(self) -> None:
        super().__init__(
            "screen",
            "The TUI screen with its focus header; --head: the header only.",
            Flag("head", "only the focus header", "head"),
        )

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        lines = session.bridge().screen().splitlines()
        if namespace.head and SCREEN_RULE in lines:
            lines = lines[: lines.index(SCREEN_RULE)]
        session.console.write(lines)


class ProposalsCommand(CopilotCommand):
    """Command: lists the pending (or all) proposals of the session."""

    def __init__(self) -> None:
        super().__init__(
            "proposals",
            "Pending proposals; --all: also accepted, rejected, expired, failed.",
            Flag("all", "all proposals of the session", "all"),
        )

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        proposals = session.bridge().proposals()
        if not namespace.all:
            proposals = pending(proposals)
        session.console.write([proposal_line(proposal) for proposal in proposals])


class ProposeCommand(CopilotCommand):
    """Command: places a ghost proposal the human accepts or rejects (07 §7.4)."""

    def __init__(self) -> None:
        super().__init__(
            "propose",
            "Propose a write command to the human in the TUI; needs --reason.",
            Positional("card", "card id or title; - for new and lane-meaning"),
            Rest(
                "words",
                "command and its arguments",
                "<command> <args…> --reason <text>",
            ),
        )

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        ensure_ai(session, self.name)
        bridge = session.bridge()
        bridge.ensure_alive()
        words, reason = split_reason(tuple(namespace.words))
        line = command_line(namespace.card, words)
        commands = proposed_commands(line, session)
        proposals = bridge.propose(commands, reason, session.ports.clock.now())
        ids = ", ".join(proposal.id for proposal in proposals)
        session.console.write([f"OK {ids} proposed: {' '.join(line)}"])


def ensure_ai(session: Session, command: str) -> None:
    """Co-pilot write commands are for the AI only."""
    if session.actor is Actor.AI:
        return
    raise NotAllowedError(f"{command} is only for actor ai (MT_ACTOR=ai or --ai)")


def split_reason(words: Sequence[str]) -> tuple[list[str], str]:
    """The words without `--reason <text>`, and the text."""
    if REASON_OPTION not in words:
        raise UsageError(f"mt propose: {REASON_OPTION} is required")
    at = list(words).index(REASON_OPTION)
    reason = " ".join(words[at + 1 : at + 2]).strip()
    if not reason:
        raise UsageError(f"mt propose: {REASON_OPTION} needs a text")
    return [*words[:at], *words[at + 2 :]], reason


def command_line(card: str, words: Sequence[str]) -> list[str]:
    """The command line of the proposed command: `<command> [<card>] <args…>`."""
    if not words:
        raise UsageError("mt propose: no command given")
    if card == NO_CARD:
        return list(words)
    return [words[0], card, *words[1:]]


def proposed_commands(line: Sequence[str], session: Session) -> list[ProposedCommand]:
    """The registry commands of the line, checked as proposals of the AI."""
    board = session.board()
    commands = resolved_commands(line, session, board)
    for command in commands:
        board.try_out(command.name, command.arguments(), Mode.PROPOSE)
    return commands


def resolved_commands(
    line: Sequence[str], session: Session, board: Board
) -> list[ProposedCommand]:
    """The registry commands of the line; the card is given by its id."""
    commands = [
        command
        for command in registry_commands(build_registry())
        if command.name not in NOT_PROPOSABLE
    ]
    namespace = build_parser(commands).parse_args(line)
    by_name = {command.name: command for command in commands}
    recorder = session.recorder()
    by_name[getattr(namespace, COMMAND)].run(namespace, recorder)
    return [_resolved(board, name, arguments) for name, arguments in recorder.recorded]


def _resolved(board: Board, name: str, arguments: Arguments) -> ProposedCommand:
    values = {
        name: value for name, value in arguments.values().items() if value is not False
    }
    if CARD in values:
        values[CARD] = _card_id(board, str(values[CARD]))
    return ProposedCommand(name, values)


def _card_id(board: Board, reference: str) -> str:
    card = board.card(reference)
    if card.id is None:
        return reference
    return str(card.id)


def copilot_commands() -> list[CliCommand]:
    """The co-pilot subcommands of phase 5a."""
    return [ScreenCommand(), ProposeCommand(), ProposalsCommand()]
