"""The status line below the board: the selected card at a glance (05 §5.3)."""

from rich.text import Text

from mytrello.domain.card import Card
from mytrello.tui.snapshot import BoardSnapshot
from mytrello.tui.view_state import ViewState, selected_card, selected_lane

SEPARATOR = " · "
UNKNOWN_ID = "????"
NO_CARDS = "no cards"
URGENT = "urgent"


def render_status(snapshot: BoardSnapshot, state: ViewState) -> Text:
    """`<id> · <title> · <lane> · <labels> · urgent · ai:<n> · ?<n>`, and the filter."""
    lane = selected_lane(state, snapshot).lane.name
    parts = [lane, NO_CARDS]
    card = selected_card(state, snapshot)
    if card is not None:
        parts = _card_parts(card)
    if state.card_filter.label is not None:
        parts.append(f"filter: {state.card_filter.label}")
    return Text(" " + SEPARATOR.join(parts))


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
