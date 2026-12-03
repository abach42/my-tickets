"""Lane autonomy: how far the AI may go with the cards of a lane (07 §7.5)."""

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import override

from mytrello.core.cards import CardRepository
from mytrello.core.pipeline import Invocation, Mode, Target
from mytrello.core.repository import BoardRepository
from mytrello.domain.actor import Actor
from mytrello.domain.checks import Check
from mytrello.domain.errors import NotAllowedError
from mytrello.domain.lane import Autonomy, Lane


class Access(StrEnum):
    """What the AI wants in a lane."""

    WRITE = "write"
    PROPOSE = "propose"
    ENTER = "enter"


MODE_ACCESS = {Mode.RUN: Access.WRITE, Mode.PROPOSE: Access.PROPOSE}


class AutonomyLevel(ABC):
    """Strategy: one autonomy level decides which accesses it permits."""

    @abstractmethod
    def permit(self, lane: Lane, access: Access) -> None:
        """Pass if the access is allowed in the lane; raise NotAllowedError if not."""


class ActLevel(AutonomyLevel):
    """`act`: the AI may write and propose."""

    @override
    def permit(self, lane: Lane, access: Access) -> None:
        return


class ProposeLevel(AutonomyLevel):
    """`propose`: the AI may only propose for the cards of the lane."""

    @override
    def permit(self, lane: Lane, access: Access) -> None:
        if access is not Access.WRITE:
            return
        message = f'lane "{lane.name}" allows proposals only, use mt propose'
        raise NotAllowedError(message)


class NoneLevel(AutonomyLevel):
    """`none`: the AI must not touch the lane; broken lanes count as `none`."""

    @override
    def permit(self, lane: Lane, access: Access) -> None:
        raise NotAllowedError(f'lane "{lane.name}" does not allow AI changes')


LEVELS: dict[Autonomy, AutonomyLevel] = {
    Autonomy.ACT: ActLevel(),
    Autonomy.PROPOSE: ProposeLevel(),
    Autonomy.NONE: NoneLevel(),
}


def autonomy_of(lane: Lane) -> Autonomy:
    """The level that applies to the lane; a broken lane file counts as none."""
    if lane.error is not None:
        return Autonomy.NONE
    return lane.autonomy


class LaneAutonomyCheck(Check[Invocation]):
    """Chain of Responsibility: AI writes and proposals must respect lane autonomy.

    The lane of the card counts; for a command without a card (`new`,
    `lane-meaning`) the named lane counts. A lane named next to a card (the
    target of `move`) must not be `none`.
    """

    def __init__(self, board: BoardRepository, cards: CardRepository) -> None:
        super().__init__()
        self._board = board
        self._cards = cards

    @override
    def _verify(self, subject: Invocation) -> None:
        if not _is_governed(subject):
            return
        for lane, access in self._accesses(subject.target, MODE_ACCESS[subject.mode]):
            LEVELS[autonomy_of(lane)].permit(lane, access)

    def _accesses(self, target: Target, access: Access) -> list[tuple[Lane, Access]]:
        if not target.card:
            return self._named(target.lane, access)
        lane = self._board.lane(self._cards.card(target.card).lane)
        return [(lane, access), *self._named(target.lane, Access.ENTER)]

    def _named(self, reference: str, access: Access) -> list[tuple[Lane, Access]]:
        if not reference:
            return []
        return [(self._board.lane(reference), access)]


def _is_governed(subject: Invocation) -> bool:
    if subject.actor is not Actor.AI or subject.is_answer:
        return False
    return subject.mode is not Mode.APPROVED
