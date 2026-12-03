"""View state of the board view: selection, filter and scroll positions."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from mytrello.domain.card import Card
from mytrello.domain.card_filter import CardFilter
from mytrello.domain.names import name_key
from mytrello.domain.ranking import recent_cards
from mytrello.tui.snapshot import BoardSnapshot, LaneView, card_key


@dataclass(frozen=True)
class Selection:
    """Selected card of one lane: by key, with its last position as fallback."""

    key: str = ""
    index: int = 0


@dataclass(frozen=True)
class ViewState:
    """Immutable view state; every change returns a new state.

    `ai_cursor` is the key of the card under the AI cursor (07 §7.6).
    """

    lane: int = 0
    selections: Mapping[str, Selection] = field(default_factory=dict)
    card_filter: CardFilter = CardFilter()
    first_lane: int = 0
    tops: Mapping[str, int] = field(default_factory=dict)
    ai_cursor: str = ""

    def selection(self, lane: str) -> Selection:
        """The selection remembered for a lane."""
        return self.selections.get(name_key(lane), Selection())

    def top(self, lane: str) -> int:
        """Index of the first card shown in a lane."""
        return self.tops.get(name_key(lane), 0)

    def with_selection(self, lane: str, selection: Selection) -> "ViewState":
        """The state with a new selection in a lane."""
        selections = {**self.selections, name_key(lane): selection}
        return replace(self, selections=selections)

    def with_top(self, lane: str, top: int) -> "ViewState":
        """The state with a new first shown card in a lane."""
        return replace(self, tops={**self.tops, name_key(lane): top})


def shown_cards(view: LaneView, state: ViewState) -> list[Card]:
    """Cards a lane shows: those passing the filter; `Done` only the newest 20."""
    accepted = [card for card in view.cards if state.card_filter.accepts(card)]
    return recent_cards(view.lane.name, accepted)


def filtered_count(view: LaneView, state: ViewState) -> int:
    """Number of cards in a lane that pass the filter, shown or not."""
    return sum(1 for card in view.cards if state.card_filter.accepts(card))


def lane_index(state: ViewState, snapshot: BoardSnapshot) -> int:
    """Selected lane index, kept inside the board."""
    return max(0, min(state.lane, len(snapshot.lanes) - 1))


def selected_lane(state: ViewState, snapshot: BoardSnapshot) -> LaneView:
    """The selected lane."""
    return snapshot.lanes[lane_index(state, snapshot)]


def card_index(state: ViewState, view: LaneView) -> int | None:
    """Index of the selected card among the shown cards; None if the lane is empty."""
    cards = shown_cards(view, state)
    if not cards:
        return None
    selection = state.selection(view.lane.name)
    keys = [card_key(card) for card in cards]
    if selection.key in keys:
        return keys.index(selection.key)
    return min(selection.index, len(cards) - 1)


def selected_card(state: ViewState, snapshot: BoardSnapshot) -> Card | None:
    """The selected card; None if the selected lane shows no card."""
    view = selected_lane(state, snapshot)
    index = card_index(state, view)
    if index is None:
        return None
    return shown_cards(view, state)[index]


def step_lane(state: ViewState, snapshot: BoardSnapshot, delta: int) -> ViewState:
    """Select the lane `delta` positions to the right (left if negative)."""
    target = lane_index(state, snapshot) + delta
    return replace(state, lane=max(0, min(target, len(snapshot.lanes) - 1)))


def step_card(state: ViewState, snapshot: BoardSnapshot, delta: int) -> ViewState:
    """Select the card `delta` positions further down (up if negative)."""
    view = selected_lane(state, snapshot)
    index = card_index(state, view)
    if index is None:
        return state
    cards = shown_cards(view, state)
    target = max(0, min(index + delta, len(cards) - 1))
    selection = Selection(card_key(cards[target]), target)
    return state.with_selection(view.lane.name, selection)


def focus_card(state: ViewState, snapshot: BoardSnapshot, key: str) -> ViewState:
    """Select the card with the given key in its lane; unchanged if it is not shown."""
    for number, view in enumerate(snapshot.lanes):
        keys = [card_key(card) for card in shown_cards(view, state)]
        if key not in keys:
            continue
        focused = replace(state, lane=number)
        return focused.with_selection(view.lane.name, Selection(key, keys.index(key)))
    return state


def is_shown(state: ViewState, snapshot: BoardSnapshot, key: str) -> bool:
    """Whether the card with the given key is shown in some lane."""
    return any(
        key in {card_key(card) for card in shown_cards(view, state)}
        for view in snapshot.lanes
    )


def filtered_by(state: ViewState, label: str | None) -> ViewState:
    """The state showing only cards with the label; None shows all cards."""
    return replace(state, card_filter=CardFilter(label))
