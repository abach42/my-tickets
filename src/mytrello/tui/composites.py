"""Composite keys: one key in front of several registry commands (D-40)."""

from collections.abc import Mapping
from typing import override

from mytrello.core.registry import Arguments
from mytrello.domain.card import Card
from mytrello.domain.worklog import TaskState
from mytrello.tui.actions import (
    CARD_PARAM,
    ActionInfo,
    LabelToggleAction,
    SwitchAction,
    TuiAction,
)
from mytrello.tui.collectors import NO_CARD, NO_TASKS, task_choices
from mytrello.tui.context import ActionContext, Choice
from mytrello.tui.snapshot import card_reference

ENTRY_PARAM = "no"
TASK_STATE_COMMANDS = {
    TaskState.OPEN: "Card: Reopen AI task",
    TaskState.DONE: "Card: Close AI task",
    TaskState.REJECTED: "Card: Reject AI task",
}


class TaskStateAction(TuiAction):
    """Command: picker over the card's AI tasks, then over the states to set."""

    def __init__(self, info: ActionInfo, commands: Mapping[TaskState, str]) -> None:
        super().__init__(info)
        self._commands = commands

    @override
    async def run(self, context: ActionContext) -> None:
        card = context.board.selected_card()
        if card is None:
            context.prompts.tell(NO_CARD)
            return
        number = await self._pick_task(card, context)
        if number is None:
            return
        state = await self._pick_state(card, number, context)
        if state is None:
            return
        arguments = {CARD_PARAM: card_reference(card), ENTRY_PARAM: str(number)}
        context.board.run(self._commands[state], Arguments(arguments))

    async def _pick_task(self, card: Card, context: ActionContext) -> int | None:
        choices = task_choices(card)
        if not choices:
            context.prompts.tell(NO_TASKS)
            return None
        return await context.prompts.pick(self.info.title, choices)

    async def _pick_state(
        self, card: Card, number: int, context: ActionContext
    ) -> TaskState | None:
        current = card.worklog.entry(number).state
        choices = [
            Choice(str(state), state)
            for state in self._commands
            if state is not current
        ]
        return await context.prompts.pick(f"State of #{number}", choices)


def label_toggle() -> TuiAction:
    """`l` Labels…: toggles one label on the card."""
    info = ActionInfo("Card: Labels…", "Labels…", "l", "label tag etikett")
    return LabelToggleAction(
        info, {True: "Card: Remove label", False: "Card: Add label"}
    )


def urgent_switch() -> TuiAction:
    """`u` Urgent on / off."""
    info = ActionInfo(
        "Card: Urgent on / off", "Urgent on / off", "u", "urgent sofort dringend"
    )
    return SwitchAction(
        info,
        {True: "Card: Clear urgent", False: "Card: Mark urgent"},
        lambda card: card.is_urgent,
    )


def task_state() -> TuiAction:
    """`s` AI comment state…: sets an AI task to open, done or rejected."""
    info = ActionInfo(
        "Card: AI comment state…",
        "AI comment state…",
        "s",
        "ai ki task state status erledigt abgelehnt",
    )
    return TaskStateAction(info, TASK_STATE_COMMANDS)
