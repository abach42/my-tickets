"""One `mt` call: who acts, on which board, and what it confirms."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import override

from mytrello.cli.console import Console
from mytrello.core.board import Board
from mytrello.core.discovery import locate_board
from mytrello.core.events import WriteEvent, WriteListener
from mytrello.core.pipeline import Problem, ProblemReport
from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.domain.errors import InvalidValueError
from mytrello.session.bridge import SessionBridge
from mytrello.wiring import Ports, board_at, open_board, session_bridge

ACTOR_VARIABLE = "MT_ACTOR"
CONFIRMATION = "OK"
NO_PROBLEMS = "OK no problems"


def resolve_actor(is_ai: bool, environment: Mapping[str, str]) -> Actor:
    """`--ai`, else `MT_ACTOR`; the default is the human (06 §6.4)."""
    if is_ai:
        return Actor.AI
    value = environment.get(ACTOR_VARIABLE, "").strip().lower() or Actor.HUMAN
    try:
        return Actor(value)
    except ValueError as error:
        allowed = " or ".join(Actor)
        message = f"{ACTOR_VARIABLE} must be {allowed}, found {value!r}"
        raise InvalidValueError(message) from error


class TextProblemReport(ProblemReport):
    """`check` output: one `<location>: <problem>` line per finding."""

    def __init__(self, console: Console) -> None:
        self._console = console

    @override
    def show(self, problems: Sequence[Problem]) -> None:
        if not problems:
            self._console.write([NO_PROBLEMS])
            return
        lines = [f"{problem.location}: {problem.message}" for problem in problems]
        self._console.write(lines)


class Confirmation(WriteListener):
    """Observer: remembers the last completed write for the one `OK` line."""

    def __init__(self) -> None:
        self.events: list[WriteEvent] = []

    @override
    def on_write(self, event: WriteEvent) -> None:
        self.events.append(event)

    def lines(self) -> list[str]:
        """The confirmation line of the last write; none if nothing was written.

        A call that runs several registry commands (`label +a -b`) confirms once,
        with the summary of its last write.
        """
        return [f"{CONFIRMATION} {event.summary}" for event in self.events[-1:]]


@dataclass(frozen=True)
class SessionOptions:
    """Global options of `mt`: `--board` and the resolved actor."""

    board: str | None
    actor: Actor


class Session:
    """The context of one `mt` call, handed to every subcommand."""

    def __init__(self, console: Console, options: SessionOptions, ports: Ports) -> None:
        self._console = console
        self._options = options
        self._ports = ports
        self._confirmation = Confirmation()

    @property
    def console(self) -> Console:
        """Streams, environment and working directory."""
        return self._console

    @property
    def actor(self) -> Actor:
        """Who acts in this call."""
        return self._options.actor

    def root(self) -> Path:
        """Root directory of the board this call works on (01 §1.7)."""
        return locate_board(
            self._options.board, self._console.environment, self._console.cwd
        )

    def board(self) -> Board:
        """The board this call works on, read fresh from disk."""
        return self._listened(open_board(self.root(), self._ports))

    @property
    def ports(self) -> Ports:
        """Clock, ids and the other ports of this call."""
        return self._ports

    def bridge(self) -> SessionBridge:
        """The co-pilot session bridge of the board (07 §7.2)."""
        return session_bridge(self.root(), self._ports)

    def run(self, command: str, arguments: Arguments) -> None:
        """Run a registry command on the board as the acting actor."""
        self.board().run(command, arguments, self.actor)

    def recorder(self) -> "RecordingSession":
        """The same call, but registry commands are recorded instead of run."""
        return RecordingSession(self._console, self._options, self._ports)

    def run_at(self, root: Path, command: str, arguments: Arguments) -> None:
        """Run a registry command on a root that need not be a board yet (`init`)."""
        self._listened(board_at(root, self._ports)).run(command, arguments, self.actor)

    def confirm(self) -> None:
        """Print the confirmation line of the writes of this call."""
        self._console.write(self._confirmation.lines())

    def _listened(self, board: Board) -> Board:
        board.subscribe(self._confirmation)
        return board


class RecordingSession(Session):
    """A session that records registry commands instead of running them.

    `mt propose` parses its command with the generated subcommands and gets
    the registry commands they would run (Phase 2 handover).
    """

    def __init__(self, console: Console, options: SessionOptions, ports: Ports) -> None:
        super().__init__(console, options, ports)
        self.recorded: list[tuple[str, Arguments]] = []

    @override
    def run(self, command: str, arguments: Arguments) -> None:
        self.recorded.append((command, arguments))
