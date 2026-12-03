"""What a TUI action may use: prompts, the board, the view (small interfaces)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from mytrello.core.registry import Arguments
from mytrello.domain.card import Card
from mytrello.session.proposal import Proposal
from mytrello.tui.snapshot import BoardSnapshot, LaneView
from mytrello.undo.entry import UndoEntry

if TYPE_CHECKING:
    from mytrello.tui.actions import TuiAction


@dataclass(frozen=True)
class Choice[T]:
    """One entry of a picker: what is shown, what is returned, extra search words."""

    label: str
    value: T
    search: str = ""


class Prompts(Protocol):
    """The overlays that ask the human (05 §5.2)."""

    async def line(self, prompt: str, value: str) -> str | None:
        """Single-line input; None if cancelled."""
        ...

    async def text(self, prompt: str, value: str) -> str | None:
        """Multi-line editor; None if cancelled."""
        ...

    async def pick[T](self, prompt: str, choices: Sequence[Choice[T]]) -> T | None:
        """Fuzzy picker; None if cancelled."""
        ...

    async def confirm(self, question: str) -> bool:
        """Yes or no."""
        ...

    def tell(self, message: str) -> None:
        """A short message that needs no answer."""
        ...

    def show(self, title: str, lines: Sequence[str]) -> None:
        """A titled list of lines that needs no answer."""
        ...


class BoardAccess(Protocol):
    """The board as the view shows it, and the one way to change it."""

    @property
    def snapshot(self) -> BoardSnapshot:
        """What the view shows."""
        ...

    def selected_card(self) -> Card | None:
        """The selected card, if the selected lane shows any."""
        ...

    def selected_lane(self) -> LaneView:
        """The selected lane."""
        ...

    def run(self, command: str, arguments: Arguments) -> None:
        """Run a registry command as the human; errors are told, not raised."""
        ...


class ProposalAccess(Protocol):
    """The human's decisions on the AI's proposals; errors are told, not raised."""

    def accept(self, proposal: Proposal) -> None:
        """Run the proposed command (as the AI, approved by the human)."""
        ...

    def reject(self, proposal: Proposal) -> None:
        """Turn the proposal down."""
        ...


class Summoning(Protocol):
    """The human talks to the AI in the session (07 §7.7)."""

    def screen(self) -> str:
        """The screen as the AI sees it now."""
        ...

    def ask(self, text: str, screen: str) -> None:
        """`?`: a request about the screen; it also ends a pause."""
        ...

    def resume(self) -> None:
        """*AI: Resume*: the AI may act again."""
        ...

    def announce(self, line: str) -> None:
        """Put a line in the activity line."""
        ...


class CopilotSide(Summoning, Protocol):
    """What a view needs from the co-pilot: activity line, cursor, interrupt."""

    @property
    def activity(self) -> str:
        """The activity line; empty when there is nothing to show."""
        ...

    def cursor(self) -> str:
        """Key of the card under the AI cursor; empty once it has faded."""
        ...

    def clear_activity(self) -> None:
        """Esc: the activity line goes away."""
        ...

    def interrupt(self) -> None:
        """A key of the human: queued AI actions are cancelled, the AI paused."""
        ...


class UndoAccess(Protocol):
    """The undo store of the AI writes (07 §7.6)."""

    def entries(self) -> list[UndoEntry]:
        """All undoable AI writes, oldest first."""
        ...

    def chain(self, entry: UndoEntry) -> list[UndoEntry]:
        """What undoing the entry undoes: newer writes on its files first."""
        ...

    def changed(self, entry: UndoEntry) -> list[str]:
        """Paths changed after the AI wrote them."""
        ...

    def undo(self, entry: UndoEntry) -> None:
        """Restore the paths of the entry's chain."""
        ...


class Navigation(Protocol):
    """View changes that do not touch the board files."""

    def follow(self, reference: str) -> None:
        """Select the card with the id, wherever it is shown now."""
        ...

    def show_card(self, card: Card) -> None:
        """Select the card if it is shown, otherwise open it."""
        ...

    def open_card(self, card: Card) -> None:
        """Open the card view."""
        ...

    def filter_by(self, label: str | None) -> None:
        """Show only cards with the label; None shows all."""
        ...

    def reload(self) -> None:
        """Read the board from disk again."""
        ...

    def quit(self) -> None:
        """Leave the TUI."""
        ...


class ActionContext(Protocol):
    """Everything an action works with."""

    @property
    def prompts(self) -> Prompts:
        """Overlays."""
        ...

    @property
    def board(self) -> BoardAccess:
        """The board."""
        ...

    @property
    def view(self) -> Navigation:
        """The view."""
        ...

    @property
    def actions(self) -> Sequence["TuiAction"]:
        """All actions of the current screen, for the command line."""
        ...

    @property
    def proposals(self) -> ProposalAccess:
        """The AI's proposals."""
        ...

    @property
    def copilot(self) -> Summoning:
        """The AI of the session."""
        ...

    @property
    def undo(self) -> UndoAccess:
        """The undo store of the AI writes."""
        ...


@dataclass(frozen=True)
class ScreenContext:
    """What the actions of a screen work with (an `ActionContext`)."""

    prompts: Prompts
    board: BoardAccess
    view: Navigation
    actions: Sequence["TuiAction"]
    proposals: ProposalAccess
    copilot: Summoning
    undo: UndoAccess
