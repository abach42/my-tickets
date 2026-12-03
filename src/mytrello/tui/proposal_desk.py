"""The human's side of the AI's proposals: see, accept, reject, expire (07 §7.4)."""

from mytrello.core.board import Board
from mytrello.core.pipeline import Mode
from mytrello.domain.errors import MytrelloError
from mytrello.session.bridge import SessionBridge, Verdict
from mytrello.session.proposal import Proposal, ProposalState


class ProposalDesk:
    """Accepting runs the command through the registry as the AI, human-approved."""

    def __init__(self, board: Board, bridge: SessionBridge) -> None:
        self._board = board
        self._bridge = bridge

    def pending(self) -> tuple[Proposal, ...]:
        """The proposals waiting for the human, oldest first."""
        return tuple(self._bridge.pending())

    def expire_stale(self) -> None:
        """Proposals that can no longer run (card gone, already done) expire."""
        for proposal in self._bridge.pending():
            problem = self._problem(proposal)
            if not problem:
                continue
            self._bridge.settle(Verdict(proposal.id, ProposalState.EXPIRED, problem))

    def accept(self, proposal: Proposal) -> None:
        """Run the proposed command; a failure is recorded and raised."""
        command = proposal.command
        try:
            self._board.approve(command.name, command.arguments())
        except MytrelloError as error:
            self._bridge.settle(Verdict(proposal.id, ProposalState.FAILED, str(error)))
            raise
        self._bridge.settle(Verdict(proposal.id, ProposalState.ACCEPTED))

    def reject(self, proposal: Proposal) -> None:
        """The human does not want it; the AI learns from it (`mt proposals --all`)."""
        self._bridge.settle(Verdict(proposal.id, ProposalState.REJECTED))

    def _problem(self, proposal: Proposal) -> str:
        command = proposal.command
        try:
            self._board.try_out(command.name, command.arguments(), Mode.APPROVED)
        except MytrelloError as error:
            return str(error)
        return ""
