"""The queue of AI actions the TUI executes visibly (07 §7.6)."""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

from mytrello.domain.errors import NotAllowedError, NotFoundError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.action import (
    Action,
    ActionState,
    Outcome,
    next_action_id,
    queued,
)
from mytrello.session.proposal import ProposedCommand

if TYPE_CHECKING:
    from mytrello.session.files import SessionFiles

PAUSED = "paused by human"
CANCELLED = "cancelled by human"


class Liveness(Protocol):
    """Whether a TUI session runs and whether the human paused the AI."""

    def ensure_alive(self) -> None:
        """Raise NoSessionError unless a TUI session runs."""
        ...

    def is_paused(self) -> bool:
        """Whether the human paused the AI."""
        ...


class ActionQueue:
    """Mediator part: the AI queues commands; the TUI runs and settles them."""

    def __init__(self, files: "SessionFiles", session: Liveness) -> None:
        self._files = files
        self._session = session

    def enqueue(
        self, commands: Sequence[ProposedCommand], at: Timestamp
    ) -> list[Action]:
        """Queue one action per command; returns them with their ids.

        Refused while the human has paused the AI.
        """
        self._session.ensure_alive()
        if self._session.is_paused():
            raise NotAllowedError(PAUSED)
        known = self._files.actions()
        added: list[Action] = []
        for command in commands:
            action_id = next_action_id([*known, *added])
            added.append(Action(action_id, at, ActionState.QUEUED, command))
        self._files.write_actions([*known, *added])
        return added

    def actions(self) -> list[Action]:
        """All actions of the session, oldest first."""
        return self._files.actions()

    def action(self, action_id: str) -> Action:
        """The action with the id."""
        found = [action for action in self.actions() if action.id == action_id]
        if not found:
            raise NotFoundError(f"action {action_id} not found")
        return found[0]

    def queued(self) -> list[Action]:
        """The actions still to run, oldest first."""
        return queued(self.actions())

    def settle(self, outcome: Outcome) -> None:
        """Record how an action ended."""
        actions = self.actions()
        ids = [action.id for action in actions]
        if outcome.action not in ids:
            raise NotFoundError(f"action {outcome.action} not found")
        index = ids.index(outcome.action)
        actions[index] = actions[index].finished(outcome)
        self._files.write_actions(actions)

    def cancel_queued(self) -> None:
        """The human interrupted: every queued action is cancelled."""
        cancelled = Outcome("", ActionState.CANCELLED, error=CANCELLED)
        actions = [_cancelled(action, cancelled) for action in self.actions()]
        self._files.write_actions(actions)


def _cancelled(action: Action, cancelled: Outcome) -> Action:
    if not action.is_queued:
        return action
    return action.finished(cancelled)
