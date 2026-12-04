"""Co-pilot commands of `mt` that act and talk (07 §7.6–7.8): `act`, `say`."""

import argparse
from collections.abc import Sequence
from typing import override

from mytrello.cli.arguments import Positional, Rest
from mytrello.cli.copilot_commands import (
    CopilotCommand,
    command_line,
    ensure_ai,
    resolved_commands,
)
from mytrello.cli.session import Session
from mytrello.domain.errors import ActionFailedError, InvalidValueError
from mytrello.session.action import Action, ActionState
from mytrello.session.bridge import SessionBridge

POLL_SECONDS = 0.2
STDIN = "-"


class ActCommand(CopilotCommand):
    """Command: the TUI executes a write command visibly; waits for the result."""

    def __init__(self) -> None:
        super().__init__(
            "act",
            "Run a write command visibly in the TUI and wait for its result.",
            Positional("card", "card id or title; - for new and lane-meaning"),
            Rest("words", "command and its arguments", "<command> <args…>"),
        )

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        ensure_ai(session, self.name)
        bridge = session.bridge()
        bridge.ensure_alive()
        board = session.board()
        line = command_line(namespace.card, tuple(namespace.words))
        commands = resolved_commands(line, session, board)
        for command in commands:
            board.rehearse(command.name, command.arguments())
        queued = bridge.queue.enqueue(commands, session.ports.clock.now())
        finished = _finished(bridge, [action.id for action in queued], session)
        session.console.write([f"OK {finished[-1].result}"])


def _finished(
    bridge: SessionBridge, ids: Sequence[str], session: Session
) -> list[Action]:
    """Wait until the TUI ran every action; a failed or cancelled one raises."""
    while True:
        actions = [bridge.queue.action(action_id) for action_id in ids]
        if not any(action.is_queued for action in actions):
            return _succeeded(actions)
        bridge.ensure_alive()
        session.ports.ticker.wait(POLL_SECONDS)


def _succeeded(actions: Sequence[Action]) -> list[Action]:
    failed = [action for action in actions if action.state is not ActionState.DONE]
    if not failed:
        return list(actions)
    action = failed[0]
    raise ActionFailedError(f"{action.id} {action.state}: {action.error}")


class SayCommand(CopilotCommand):
    """Command: a short message to the human in the activity line (07 §7.7)."""

    def __init__(self) -> None:
        super().__init__(
            "say",
            "Show a short message to the human in the activity line.",
            Rest("words", "the text; - reads it from stdin", "<text>"),
        )

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        ensure_ai(session, self.name)
        text = " ".join(namespace.words).strip()
        if text == STDIN:
            text = session.console.stdin.read().strip()
        if not text:
            raise InvalidValueError("mt say: no text given")
        session.bridge().messages.say(text, session.ports.clock.now())
        session.console.write(["OK said"])


def action_commands() -> list[CopilotCommand]:
    """The co-pilot subcommands of phase 5b."""
    return [ActCommand(), SayCommand()]
