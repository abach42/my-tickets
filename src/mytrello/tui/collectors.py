"""How the TUI asks for each kind of parameter (Strategy per `ParamKind`)."""

from collections.abc import Mapping
from typing import Protocol, override

from mytrello.core.registry import (
    ArgumentValue,
    CommandSpec,
    Param,
    ParamKind,
)
from mytrello.domain.errors import InvalidValueError
from mytrello.tui.context import ActionContext, Choice
from mytrello.tui.prefills import prefill
from mytrello.tui.request import ParamRequest
from mytrello.tui.snapshot import card_reference

NO_CARD = "No card selected."
CARD_PARAM = "card"


class ParamCollector(Protocol):
    """Strategy: gets the value of one parameter, from the view or the human."""

    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        """The value; None if the human cancelled or nothing fits."""
        ...


type Collectors = Mapping[ParamKind, ParamCollector]


async def collect_values(
    spec: CommandSpec, collectors: Collectors, context: ActionContext
) -> dict[str, ArgumentValue] | None:
    """Values of all required parameters in order; optional ones are not asked."""
    values: dict[str, ArgumentValue] = {}
    for param in spec.params:
        if not param.is_required:
            continue
        value = await _collector(collectors, param).collect(
            ParamRequest(spec, param, values), context
        )
        if value is None:
            return None
        values[param.name] = value
    return values


def _collector(collectors: Collectors, param: Param) -> ParamCollector:
    collector = collectors.get(param.kind)
    if collector is None:
        raise InvalidValueError(f"this screen cannot ask for a {param.kind}")
    return collector


class SelectedCard(ParamCollector):
    """`card`: the selected card."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        card = context.board.selected_card()
        if card is None:
            context.prompts.tell(NO_CARD)
            return None
        return card_reference(card)


class LaneParam(ParamCollector):
    """`lane`: the target lane of a card command (picker), else the selected lane."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        current = context.board.selected_lane().lane.name
        if CARD_PARAM not in request.collected:
            return current
        lanes = [view.lane.name for view in context.board.snapshot.lanes]
        choices = [Choice(name, name) for name in lanes if name != current]
        return await context.prompts.pick(request.prompt, choices)


class LineInput(ParamCollector):
    """Titles, names and numbers: single-line input, prefilled where it helps."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        return await context.prompts.line(request.prompt, prefill(request, context))


class TextInput(ParamCollector):
    """Free texts: the multi-line editor, prefilled with the current text."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        return await context.prompts.text(request.prompt, prefill(request, context))


class LabelPick(ParamCollector):
    """`label`: one of the labels defined on the board."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        labels = context.board.snapshot.settings.labels
        choices = [
            Choice(f"{label}  ({color})", label) for label, color in labels.items()
        ]
        return await context.prompts.pick(request.prompt, choices)


class LabelsPick(ParamCollector):
    """`labels`: one label, defined on the board or found on the selected card."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        names = list(context.board.snapshot.settings.labels)
        card = context.board.selected_card()
        if card is not None:
            names.extend(label for label in card.labels if label not in names)
        label = await context.prompts.pick(
            request.prompt, [Choice(name, name) for name in names]
        )
        if label is None:
            return None
        return (label,)


class ChoicePick(ParamCollector):
    """Enumerated values (label color, AI autonomy): a picker over the choices."""

    @override
    async def collect(
        self, request: ParamRequest, context: ActionContext
    ) -> ArgumentValue | None:
        choices = [Choice(value, value) for value in request.param.choices]
        return await context.prompts.pick(request.prompt, choices)


def board_collectors() -> dict[ParamKind, ParamCollector]:
    """The collectors of the board view (`entry` follows with the card view)."""
    line = LineInput()
    return {
        ParamKind.CARD: SelectedCard(),
        ParamKind.LANE: LaneParam(),
        ParamKind.TITLE: line,
        ParamKind.NAME: line,
        ParamKind.NUMBER: line,
        ParamKind.TEXT: TextInput(),
        ParamKind.LABEL: LabelPick(),
        ParamKind.LABELS: LabelsPick(),
        ParamKind.CHOICE: ChoicePick(),
    }
