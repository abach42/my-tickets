"""Text the inputs and the editor start with: the value being changed."""

from collections.abc import Callable

from mytrello.domain.names import name_key
from mytrello.tui.context import ActionContext
from mytrello.tui.request import ParamRequest

type Prefill = Callable[[ParamRequest, ActionContext], str]


def _card_title(_request: ParamRequest, context: ActionContext) -> str:
    card = context.board.selected_card()
    if card is None:
        return ""
    return card.title


def _card_description(_request: ParamRequest, context: ActionContext) -> str:
    card = context.board.selected_card()
    if card is None:
        return ""
    return card.description


def _lane_meaning(request: ParamRequest, context: ActionContext) -> str:
    wanted = name_key(request.collected_text("lane"))
    meanings = [
        view.lane.meaning
        for view in context.board.snapshot.lanes
        if name_key(view.lane.name) == wanted
    ]
    return next(iter(meanings), "")


def _board_description(_request: ParamRequest, context: ActionContext) -> str:
    return context.board.snapshot.settings.description


def _min_column_width(_request: ParamRequest, context: ActionContext) -> str:
    return str(context.board.snapshot.settings.min_column_width)


def _collected(name: str) -> Prefill:
    return lambda request, _context: request.collected_text(name)


PREFILLS: dict[str, Prefill] = {
    "Card: Rename": _card_title,
    "Card: Edit description": _card_description,
    "Lane: Rename": _collected("lane"),
    "Lane: Edit meaning": _lane_meaning,
    "Board: Rename label": _collected("label"),
    "Board: Edit description": _board_description,
    "Board: Set minimum column width": _min_column_width,
}


def prefill(request: ParamRequest, context: ActionContext) -> str:
    """Start text for the parameter; empty for new values."""
    fill = PREFILLS.get(request.spec.name)
    if fill is None:
        return ""
    return fill(request, context)
