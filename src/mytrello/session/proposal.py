"""Ghost proposals: registry commands of the AI waiting for the human (07 §7.4)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum

from mytrello.core.registry import Arguments, ArgumentValue
from mytrello.domain.timestamp import Timestamp

CARD = "card"
LANE = "lane"
ID_PREFIX = "P"


class ProposalState(StrEnum):
    """Where a proposal stands; only `pending` ones are shown."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"
    FAILED = "failed"


@dataclass(frozen=True)
class ProposedCommand:
    """A registry command and its arguments; the card is given by id."""

    name: str
    values: Mapping[str, ArgumentValue] = field(default_factory=dict)

    @property
    def card(self) -> str:
        """Id of the card the command works on; empty for `new`, `lane-meaning`."""
        return str(self.values.get(CARD, ""))

    @property
    def lane(self) -> str:
        """The lane named in the arguments (target of `move`, lane of `new`)."""
        return str(self.values.get(LANE, ""))

    def arguments(self) -> Arguments:
        """The arguments, ready for the registry."""
        return Arguments(self.values)


@dataclass(frozen=True)
class Proposal:
    """One proposal: id, when, state, the command, why, and the error if it failed."""

    id: str
    at: Timestamp
    state: ProposalState
    command: ProposedCommand
    reason: str
    error: str = ""

    @property
    def is_pending(self) -> bool:
        """Whether the human has not decided yet."""
        return self.state is ProposalState.PENDING

    def settled(self, state: ProposalState, error: str = "") -> "Proposal":
        """The proposal in its final state."""
        return replace(self, state=state, error=error)


def next_proposal_id(proposals: Iterable[Proposal]) -> str:
    """`P<n>` with n one higher than every id of the session."""
    numbers = [_number(proposal.id) for proposal in proposals]
    return f"{ID_PREFIX}{max(numbers, default=0) + 1}"


def pending(proposals: Iterable[Proposal]) -> list[Proposal]:
    """The proposals still waiting for the human, oldest first."""
    return [proposal for proposal in proposals if proposal.is_pending]


def _number(proposal_id: str) -> int:
    digits = proposal_id.removeprefix(ID_PREFIX)
    if not digits.isdigit():
        return 0
    return int(digits)
