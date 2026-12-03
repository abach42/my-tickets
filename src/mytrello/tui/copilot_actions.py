"""Actions on the AI's proposals: accept, reject, next, show (07 §7.4, §7.9)."""

from collections.abc import Callable
from typing import override

from mytrello.session.proposal import Proposal
from mytrello.session.proposal_text import proposal_line
from mytrello.tui.actions import ActionInfo, RetitledAction, TuiAction
from mytrello.tui.ai_actions import ai_actions
from mytrello.tui.context import ActionContext, BoardAccess, ProposalAccess
from mytrello.tui.ghosts import card_proposals, lane_proposals
from mytrello.tui.snapshot import card_key

NO_PROPOSAL = "No AI proposal here."
NO_PROPOSALS = "No pending AI proposals."
SHOW_TITLE = "AI proposals"
ACCEPT = ActionInfo(
    "AI: Accept proposal", "Accept AI proposal", "tab", "ai ki proposal vorschlag"
)
REJECT = ActionInfo(
    "AI: Reject proposal", "Reject AI proposal", "delete", "ai ki proposal ablehnen"
)
NEXT = ActionInfo(
    "AI: Next proposal", "Next AI proposal", "full_stop", "ai ki proposal nächster"
)
SHOW = ActionInfo("AI: Show proposals", "Show AI proposals", None, "ai ki proposals")

type Scope = Callable[[BoardAccess], list[Proposal]]
type Decision = Callable[[ProposalAccess, Proposal], None]


def board_scope(board: BoardAccess) -> list[Proposal]:
    """Board view: proposals on the selected card, then those of its lane."""
    proposals = board.snapshot.proposals
    lane = lane_proposals(proposals, board.selected_lane().lane.name)
    return [*card_scope(board), *lane]


def card_scope(board: BoardAccess) -> list[Proposal]:
    """Card view: the proposals on the open card."""
    card = board.selected_card()
    if card is None:
        return []
    return card_proposals(board.snapshot.proposals, card)


class ProposalAction(TuiAction):
    """Command: an action on proposals; offered only while some are pending."""

    @override
    def offered(self, board: BoardAccess) -> TuiAction | None:
        if not board.snapshot.proposals:
            return None
        return self


class DecideAction(ProposalAction):
    """Command: accepts or rejects the oldest proposal at the selection."""

    def __init__(self, info: ActionInfo, decision: Decision, scope: Scope) -> None:
        super().__init__(info)
        self._decision = decision
        self._scope = scope

    @override
    async def run(self, context: ActionContext) -> None:
        proposals = self._scope(context.board)
        if not proposals:
            context.prompts.tell(NO_PROPOSAL)
            return
        proposal = proposals[0]
        self._decision(context.proposals, proposal)
        if proposal.command.card:
            context.view.follow(proposal.command.card)

    @override
    def offered(self, board: BoardAccess) -> TuiAction | None:
        if super().offered(board) is None:
            return None
        count = len(self._scope(board))
        if count <= 1:
            return self
        return RetitledAction(self, f"{self.info.title} 1/{count}")


class NextProposalAction(ProposalAction):
    """Command: selects (or opens) the next card that has a pending proposal."""

    @override
    async def run(self, context: ActionContext) -> None:
        snapshot = context.board.snapshot
        cards = [
            card
            for card in snapshot.all_cards()
            if card_proposals(snapshot.proposals, card)
        ]
        if not cards:
            context.prompts.tell(NO_PROPOSALS)
            return
        keys = [card_key(card) for card in cards]
        current = context.board.selected_card()
        position = 0
        if current is not None and card_key(current) in keys:
            position = keys.index(card_key(current)) + 1
        context.view.show_card(cards[position % len(cards)])


class ShowProposalsAction(TuiAction):
    """Command: lists all pending proposals with their reasons."""

    @override
    async def run(self, context: ActionContext) -> None:
        proposals = context.board.snapshot.proposals
        lines = [proposal_line(proposal) for proposal in proposals]
        context.prompts.show(SHOW_TITLE, lines or [NO_PROPOSALS])


def _accept(access: ProposalAccess, proposal: Proposal) -> None:
    access.accept(proposal)


def _reject(access: ProposalAccess, proposal: Proposal) -> None:
    access.reject(proposal)


def copilot_actions(scope: Scope) -> list[TuiAction]:
    """The co-pilot actions of a view; `scope` says which proposals Tab/Del take."""
    return [
        DecideAction(ACCEPT, _accept, scope),
        DecideAction(REJECT, _reject, scope),
        NextProposalAction(NEXT),
        ShowProposalsAction(SHOW),
        *ai_actions(),
    ]
