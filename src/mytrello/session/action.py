"""Actions: registry commands of the AI the TUI executes visibly (07 §7.6)."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

from mytrello.domain.numbering import next_id
from mytrello.domain.timestamp import Timestamp
from mytrello.session.proposal import ProposedCommand

ID_PREFIX = "A"


class ActionState(StrEnum):
    """Where an action stands; only `queued` ones are still to run."""

    QUEUED = "queued"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Action:
    """One queued command: id, when, state, and what came out of it."""

    id: str
    at: Timestamp
    state: ActionState
    command: ProposedCommand
    result: str = ""
    error: str = ""

    @property
    def is_queued(self) -> bool:
        """Whether the TUI has not run it yet."""
        return self.state is ActionState.QUEUED

    def finished(self, outcome: "Outcome") -> "Action":
        """The action in its final state."""
        return replace(
            self, state=outcome.state, result=outcome.result, error=outcome.error
        )


@dataclass(frozen=True)
class Outcome:
    """How an action ended: done with the confirmation, failed with the error."""

    action: str
    state: ActionState
    result: str = ""
    error: str = ""


def next_action_id(actions: Iterable[Action]) -> str:
    """`A<n>` with n one higher than every id of the session."""
    return next_id(ID_PREFIX, (action.id for action in actions))


def queued(actions: Iterable[Action]) -> list[Action]:
    """The actions still to run, oldest first."""
    return [action for action in actions if action.is_queued]
