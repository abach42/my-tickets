"""Which writes an undo store records (Strategy)."""

from typing import Protocol, override

from mytrello.core.pipeline import Invocation
from mytrello.domain.actor import Actor

DELETE_CARD = "Card: Delete"


class RecordPolicy(Protocol):
    """Strategy: decides whether a write is snapshotted."""

    def records(self, invocation: Invocation) -> bool:
        """Whether the store keeps a snapshot of this write."""
        ...


class AiWrites(RecordPolicy):
    """Every write of the AI, in any mode (07 §7.6)."""

    @override
    def records(self, invocation: Invocation) -> bool:
        return invocation.actor is Actor.AI


class HumanCardDeletions(RecordPolicy):
    """*Card: Delete* of the human, so a deleted card can be restored (D-56)."""

    @override
    def records(self, invocation: Invocation) -> bool:
        return invocation.actor is Actor.HUMAN and invocation.command == DELETE_CARD
