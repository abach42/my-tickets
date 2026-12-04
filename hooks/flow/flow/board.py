"""The mt board as flow uses it: find cards by Jira key, move, note, create."""

from collections.abc import Sequence
from pathlib import Path
from typing import override

from mytrello.core.board import Board
from mytrello.core.pipeline import Problem, ProblemReport
from mytrello.core.registry import Arguments, ArgumentValue
from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.worklog import EntryType
from mytrello.wiring import Ports, open_board

from flow.config import NOTE_PREFIX, ticket_key


class SilentReport(ProblemReport):
    """flow never runs `check`."""

    @override
    def show(self, problems: Sequence[Problem]) -> None:
        return


class FlowBoard:
    """Adapter over the mt `Board` facade; every write goes through mt as the human."""

    def __init__(self, board: Board) -> None:
        self._board = board

    @classmethod
    def at(cls, root: Path) -> "FlowBoard":
        """The board at `root`."""
        return cls(open_board(root, Ports(report=SilentReport())))

    @property
    def root(self) -> Path:
        """Root directory of the board."""
        return self._board.root

    def card_of(self, key: str) -> Card | None:
        """The card whose title carries the Jira key, in any lane."""
        cards = [
            card
            for lane in self._board.lanes()
            for card in self._board.cards(lane)
            if ticket_key(card.title) == key
        ]
        return next(iter(cards), None)

    def card(self, reference: str) -> Card:
        """The card with the id or exact title."""
        return self._board.card(reference)

    def note(self, card: Card, text: str) -> None:
        """A `flow:` note on the card, so the human sees what happened."""
        self._run("Card: Add note", card=str(card.id), text=f"{NOTE_PREFIX} {text}")

    def move(self, card: Card, lane: str) -> None:
        """Move the card to the bottom of the lane."""
        self._run("Card: Move to lane…", card=str(card.id), lane=lane)

    def create(self, title: str, lane: str, labels: tuple[str, ...], text: str) -> Card:
        """A new card at the bottom of the lane."""
        self._run("Card: New", title=title, lane=lane, labels=labels, description=text)
        return self._board.card(title)

    def ensure_label(self, name: str, color: str) -> None:
        """Define the label unless the board knows it."""
        if self._board.settings().defines(name):
            return
        self._run("Board: Define label", label=name, color=color)

    def _run(self, command: str, **values: ArgumentValue) -> None:
        self._board.run(command, Arguments(values), Actor.HUMAN)


def last_human_note(card: Card) -> str:
    """The text of the human's newest note that flow did not write; empty if none."""
    notes = [
        entry.text
        for entry in card.worklog.entries
        if entry.by is Actor.HUMAN
        and entry.type is EntryType.NOTE
        and not entry.text.startswith(NOTE_PREFIX)
    ]
    return next(reversed(notes), "")
