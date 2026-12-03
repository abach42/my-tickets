"""Model of the board view: snapshot, view state and the one way to write."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import override

from rich.text import Text

from mytrello.core.board import Board
from mytrello.core.pipeline import Problem, ProblemReport
from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.errors import MytrelloError
from mytrello.session.proposal import Proposal
from mytrello.tui.board_render import Area, render_board, scrolled
from mytrello.tui.context import BoardAccess, Prompts, ProposalAccess, UndoAccess
from mytrello.tui.presence import AiPresence
from mytrello.tui.proposal_desk import ProposalDesk
from mytrello.tui.screen_text import Focus
from mytrello.tui.snapshot import (
    BoardSnapshot,
    LaneView,
    card_key,
    card_reference,
    take_snapshot,
)
from mytrello.tui.status_line import render_status
from mytrello.tui.view_state import (
    ViewState,
    filtered_by,
    focus_card,
    is_shown,
    selected_card,
    selected_lane,
)

type Move = Callable[[ViewState, BoardSnapshot], ViewState]
PROBLEMS_TITLE = "Check board"
NO_PROBLEMS = "No problems found."
INITIAL_AREA = Area(0, 0)


class CollectedProblems(ProblemReport):
    """`check` output of the TUI: kept until the view shows it."""

    def __init__(self) -> None:
        self._pending: list[Problem] | None = None

    @override
    def show(self, problems: Sequence[Problem]) -> None:
        self._pending = list(problems)

    @property
    def pending(self) -> list[Problem] | None:
        """Problems not shown yet; None if `check` did not run since."""
        return self._pending

    def clear(self) -> None:
        """Forget the problems once they are shown."""
        self._pending = None


@dataclass(frozen=True)
class BoardModel:
    """What the board view reads and writes: board, `check` output, the AI's side."""

    board: Board
    report: CollectedProblems
    desk: ProposalDesk
    undo: UndoAccess
    presence: AiPresence


class BoardController(BoardAccess, ProposalAccess):
    """Holds what the board view shows; every write goes through `run` as human."""

    def __init__(self, model: BoardModel, prompts: Prompts) -> None:
        self._board = model.board
        self._report = model.report
        self._desk = model.desk
        self._undo = model.undo
        self._presence = model.presence
        self._proposed: frozenset[str] = frozenset()
        self._prompts = prompts
        self._area = INITIAL_AREA
        self._state = ViewState()
        self._snapshot = self._taken()

    @property
    def root(self) -> Path:
        """Root directory of the board."""
        return self._board.root

    @property
    @override
    def snapshot(self) -> BoardSnapshot:
        return self._snapshot

    @property
    def state(self) -> ViewState:
        """The current view state."""
        return self._state

    @override
    def selected_card(self) -> Card | None:
        return selected_card(self._state, self._snapshot)

    @override
    def selected_lane(self) -> LaneView:
        return selected_lane(self._state, self._snapshot)

    @override
    def run(self, command: str, arguments: Arguments) -> None:
        try:
            self._board.run(command, arguments, Actor.HUMAN)
        except (MytrelloError, OSError) as error:
            self._prompts.tell(str(error))
        self.reload()
        self._show_problems()

    @override
    def accept(self, proposal: Proposal) -> None:
        try:
            self._desk.accept(proposal)
        except (MytrelloError, OSError) as error:
            self._prompts.tell(f"AI proposal {proposal.id} failed: {error}")
        self.reload()

    @override
    def reject(self, proposal: Proposal) -> None:
        self._desk.reject(proposal)
        self.reload()

    def reload(self) -> None:
        """Read the board again; the selection stays on its card where possible.

        The AI cursor moves to the card of a new proposal.
        """
        self._desk.expire_stale()
        self._snapshot = self._taken()
        self._settle(self._state)
        self._point_at_new_proposals()

    def navigate(self, move: Move) -> None:
        """Change the view state, e.g. move the selection."""
        self._settle(move(self._state, self._snapshot))

    def follow(self, reference: str) -> None:
        """Select the card with the id or title wherever it is shown."""
        keys = [
            card_key(card)
            for card in self._snapshot.all_cards()
            if reference in {str(card.id), card.title}
        ]
        if not keys:
            return
        self._settle(focus_card(self._state, self._snapshot, keys[0]))

    def is_shown(self, card: Card) -> bool:
        """Whether the card is visible in some lane."""
        return is_shown(self._state, self._snapshot, card_key(card))

    def filter_by(self, label: str | None) -> None:
        """Show only cards with the label; None shows all."""
        self._settle(filtered_by(self._state, label))

    def resize(self, area: Area) -> None:
        """The board area got a new size."""
        self._area = area
        self._settle(self._state)

    def board_lines(self) -> list[Text]:
        """The board area as lines, with the AI cursor."""
        state = replace(self._state, ai_cursor=self._presence.cursor())
        return render_board(self._snapshot, state, self._area)

    def status(self) -> Text:
        """The status line."""
        return render_status(self._snapshot, self._state)

    def focus(self, editor: str) -> Focus:
        """The focus header of `screen.txt` for the board view."""
        card = self.selected_card()
        reference = ""
        if card is not None:
            reference = card_reference(card)
        label = self._state.card_filter.label
        shown_filter = ""
        if label is not None:
            shown_filter = f"label={label}"
        lane = self.selected_lane().lane.name
        focus = Focus("board", self.root, lane, reference, "", shown_filter, editor)
        return replace(focus, ai_cursor=self._presence.cursor())

    def ai_cursor(self) -> str:
        """Key of the card under the AI cursor; empty once it has faded."""
        return self._presence.cursor()

    def _taken(self) -> BoardSnapshot:
        snapshot = take_snapshot(self._board)
        proposals = self._desk.pending()
        undo_count = len(self._undo.entries())
        return replace(snapshot, proposals=proposals, undo_count=undo_count)

    def _point_at_new_proposals(self) -> None:
        proposals = self._snapshot.proposals
        new = [p for p in proposals if p.id not in self._proposed and p.command.card]
        self._proposed |= {proposal.id for proposal in proposals}
        if not new:
            return
        self._presence.point_at(new[-1].command.card)

    def _settle(self, state: ViewState) -> None:
        self._state = scrolled(state, self._snapshot, self._area)

    def _show_problems(self) -> None:
        problems = self._report.pending
        if problems is None:
            return
        self._report.clear()
        lines = [f"{problem.location}: {problem.message}" for problem in problems]
        self._prompts.show(PROBLEMS_TITLE, lines or [NO_PROBLEMS])
