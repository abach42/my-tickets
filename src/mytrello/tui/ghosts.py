"""Ghost proposals as the human sees them: faint, purple, italic (07 §7.4)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.domain.names import name_key
from mytrello.session.proposal import Proposal, ProposedCommand
from mytrello.tui.frames import DOUBLE, BlockLook, framed_block

GHOST_STYLE = "italic dim medium_purple1"
STRUCK_STYLE = f"{GHOST_STYLE} strike"
NEW_CARD = "Card: New"
TITLE = "title"
TEXT = "text"
LABELS = "labels"
TOP = "top"
URGENT = "urgent"
BLOCK_TITLE = "AI proposal"
QUESTION = "?"


@dataclass(frozen=True)
class CardGhost:
    """How one proposal shows on its card in a lane."""

    chip: str = ""
    is_struck: bool = False
    title: str = ""
    is_urgent: bool = False

    def chip_text(self) -> Text:
        """The marker after the labels; struck through for removals."""
        style = GHOST_STYLE
        if self.is_struck:
            style = STRUCK_STYLE
        return Text(self.chip, style)


type GhostOf = Callable[[ProposedCommand], CardGhost]


def _chip(text: str) -> GhostOf:
    return lambda _command: CardGhost(chip=text)


def _labels(sign: str, is_struck: bool) -> GhostOf:
    def ghost(command: ProposedCommand) -> CardGhost:
        names = command.arguments().items(LABELS)
        chip = " ".join(f"{sign}{name}{QUESTION}" for name in names)
        return CardGhost(chip=chip, is_struck=is_struck)

    return ghost


GHOSTS: dict[str, GhostOf] = {
    "Card: Move to lane…": lambda command: CardGhost(chip=f"→ {command.lane}?"),
    "Card: Move up": _chip("↑ up?"),
    "Card: Move down": _chip("↓ down?"),
    "Card: Move to top": _chip("↑ top?"),
    "Card: Move to bottom": _chip("↓ bottom?"),
    "Card: Add label": _labels("+", is_struck=False),
    "Card: Remove label": _labels("-", is_struck=True),
    "Card: Mark urgent": lambda _command: CardGhost(is_urgent=True),
    "Card: Clear urgent": _chip("-!?"),
    "Card: Rename": lambda command: CardGhost(
        title=command.arguments().optional_text(TITLE)
    ),
    "Card: Add note": _chip("✎ comment?"),
    "Card: Edit description": _chip("✎ description?"),
}


def card_ghost(command: ProposedCommand) -> CardGhost:
    """Strategy by command name: the ghost of a proposal on its card."""
    ghost_of = GHOSTS.get(command.name)
    if ghost_of is None:
        return CardGhost(chip=f"{command.name.split(': ', 1)[-1]}{QUESTION}")
    return ghost_of(command)


def card_proposals(proposals: Sequence[Proposal], card: Card) -> list[Proposal]:
    """The proposals for the card, oldest first."""
    if card.id is None:
        return []
    return [item for item in proposals if item.command.card == str(card.id)]


def lane_proposals(proposals: Sequence[Proposal], lane: str) -> list[Proposal]:
    """The proposals without a card that name the lane (`new`, `lane-meaning`)."""
    return [
        item
        for item in proposals
        if not item.command.card and name_key(item.command.lane) == name_key(lane)
    ]


def new_cards(proposals: Sequence[Proposal], lane: str) -> list[Proposal]:
    """The proposed new cards of the lane."""
    return [item for item in lane_proposals(proposals, lane) if _is_new(item)]


def is_placed_on_top(proposal: Proposal) -> bool:
    """Whether a proposed new card would be placed at the top of its lane."""
    arguments = proposal.command.arguments()
    return arguments.flag(TOP) or arguments.flag(URGENT)


def proposal_blocks(proposals: Sequence[Proposal], width: int) -> list[Text]:
    """Faint framed blocks for the card view, one per proposal."""
    lines: list[Text] = []
    for proposal in proposals:
        look = BlockLook(
            DOUBLE, GHOST_STYLE, BLOCK_TITLE, _right(proposal), GHOST_STYLE
        )
        lines.extend(framed_block(look, _body(proposal), width))
    return lines


def _right(proposal: Proposal) -> Text:
    return Text(f"{proposal.id} · {proposal.command.name}", GHOST_STYLE)


def _body(proposal: Proposal) -> str:
    text = proposal.command.arguments().optional_text(TEXT)
    if not text:
        ghost = card_ghost(proposal.command)
        text = ghost.chip or ghost.title or "!?"
    return f"{text.rstrip()}\n\nReason: {proposal.reason}"


def _is_new(proposal: Proposal) -> bool:
    return proposal.command.name == NEW_CARD
