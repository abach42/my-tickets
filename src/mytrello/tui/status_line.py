"""The status line below the board: the selected card at a glance (05 §5.3)."""

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.session.proposal import Proposal
from mytrello.tui.ghosts import card_proposals, lane_proposals
from mytrello.tui.snapshot import BoardSnapshot
from mytrello.tui.view_state import ViewState, selected_card, selected_lane

SEPARATOR = " · "
UNKNOWN_ID = "????"
NO_CARDS = "no cards"
URGENT = "urgent"
PROPOSAL_WORDS = {True: "proposal", False: "proposals"}


def render_status(snapshot: BoardSnapshot, state: ViewState) -> Text:
    """`<id> · <title> · <lane> · <labels> · urgent · ai:<n> · ?<n>`, and the filter."""
    lane = selected_lane(state, snapshot).lane.name
    parts = [lane, NO_CARDS]
    card = selected_card(state, snapshot)
    if card is not None:
        parts = _card_parts(card)
    if state.card_filter.label is not None:
        parts.append(f"filter: {state.card_filter.label}")
    parts.extend(_proposal_parts(snapshot, selection_proposals(snapshot, state)))
    return Text(" " + SEPARATOR.join(parts))


def selection_proposals(snapshot: BoardSnapshot, state: ViewState) -> list[Proposal]:
    """Pending proposals at the selection: on the selected card, then on its lane."""
    lane = selected_lane(state, snapshot).lane.name
    card = selected_card(state, snapshot)
    on_card: list[Proposal] = []
    if card is not None:
        on_card = card_proposals(snapshot.proposals, card)
    return [*on_card, *lane_proposals(snapshot.proposals, lane)]


def _proposal_parts(snapshot: BoardSnapshot, here: list[Proposal]) -> list[str]:
    count = len(snapshot.proposals)
    if not count:
        return []
    parts = [f"AI: {count} {PROPOSAL_WORDS[count == 1]}"]
    if here:
        parts.append(f"AI: {here[0].reason}")
    return parts


def _card_parts(card: Card) -> list[str]:
    parts = [str(card.id or UNKNOWN_ID), card.title, card.lane]
    if card.labels:
        parts.append(", ".join(card.labels))
    if card.is_urgent:
        parts.append(URGENT)
    if card.open_tasks:
        parts.append(f"ai:{card.open_tasks}")
    if card.questions:
        parts.append(f"?{card.questions}")
    return parts
