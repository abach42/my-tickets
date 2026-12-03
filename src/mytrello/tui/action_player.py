"""The TUI runs the AI's queued actions visibly, one by one (07 §7.6)."""

from dataclasses import dataclass
from typing import Protocol, override

from mytrello.core.board import Board
from mytrello.core.events import WriteEvent, WriteListener
from mytrello.domain.actor import Actor
from mytrello.domain.errors import MytrelloError
from mytrello.session.action import Action, ActionState, Outcome
from mytrello.session.action_queue import ActionQueue
from mytrello.session.proposal import ProposedCommand
from mytrello.tui.presence import Stopwatch

DELAY_SECONDS = 0.4
TITLE_SEPARATOR = ": "


class Stage(Protocol):
    """Where the actions are shown: the TUI as the human sees it."""

    def is_busy(self) -> bool:
        """Whether an editor, input or picker is open (actions wait then)."""
        ...

    def point_at(self, card: str) -> None:
        """Move the AI cursor to the card."""
        ...

    def show(self, line: str) -> None:
        """Put the line in the activity line and show the changed board."""
        ...


class CommandRunner(WriteListener):
    """Runs a command of the AI on the board; remembers its confirmation (Observer)."""

    def __init__(self, board: Board) -> None:
        self._board = board
        self._summary = ""
        board.subscribe(self)

    @property
    def summary(self) -> str:
        """The confirmation of the last write."""
        return self._summary

    @override
    def on_write(self, event: WriteEvent) -> None:
        self._summary = event.summary

    def run(self, command: ProposedCommand) -> None:
        """Run the command as the AI; lane autonomy applies (mode run)."""
        self._board.run(command.name, command.arguments(), Actor.AI)


@dataclass(frozen=True)
class Playback:
    """What the player works with: the queue, the runner and the stage."""

    queue: ActionQueue
    runner: CommandRunner
    stage: Stage


class ActionPlayer:
    """Runs queued actions: cursor to the card, 400 ms later the command.

    Ticks often; reads `actions.yaml` only after the watcher saw a change or
    after an action ran (Observer of the board watcher).
    """

    def __init__(self, playback: Playback, stopwatch: Stopwatch) -> None:
        self._queue = playback.queue
        self._runner = playback.runner
        self._stage = playback.stage
        self._stopwatch = stopwatch
        self._staged: Action | None = None
        self._staged_at = 0.0
        self._waiting = 0
        self._is_due = True

    def on_board_changed(self) -> None:
        """Files changed: there may be new actions."""
        self._is_due = True

    def has_work(self) -> bool:
        """Whether an action is about to run or waits in the queue."""
        return self._staged is not None or self._waiting > 0

    def tick(self) -> None:
        """Run the staged action when its time has come, else stage the next."""
        if self._stage.is_busy():
            return
        if self._staged is not None:
            self._run_staged(self._staged)
            return
        if not self._is_due:
            return
        self._is_due = False
        self._stage_next()

    def cancel(self) -> None:
        """The human interrupted: the queue is cancelled, nothing runs."""
        self._staged = None
        self._waiting = 0
        self._queue.cancel_queued()

    def _stage_next(self) -> None:
        queued = self._queue.queued()
        self._waiting = len(queued)
        if not queued:
            return
        self._staged = queued[0]
        self._staged_at = self._stopwatch.seconds()
        if queued[0].command.card:
            self._stage.point_at(queued[0].command.card)

    def _run_staged(self, action: Action) -> None:
        if self._stopwatch.seconds() - self._staged_at < DELAY_SECONDS:
            return
        self._staged = None
        self._is_due = True
        title = action.command.name.split(TITLE_SEPARATOR, 1)[-1]
        try:
            self._runner.run(action.command)
        except (MytrelloError, OSError) as error:
            self._queue.settle(Outcome(action.id, ActionState.FAILED, error=str(error)))
            self._stage.show(f"AI ◆ {title} failed: {error}")
            return
        summary = self._runner.summary
        self._queue.settle(Outcome(action.id, ActionState.DONE, summary))
        self._stage.show(f"AI ◆ {title} · {summary} · z undo")
