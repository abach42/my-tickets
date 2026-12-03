"""TUI actions: what a key, a panel entry or the command line runs (Command)."""

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import override

from mytrello.core.registry import Arguments, ArgumentValue, CommandSpec
from mytrello.domain.card import Card
from mytrello.tui.collectors import NO_CARD, Collectors, collect_values
from mytrello.tui.context import ActionContext, BoardAccess, Choice
from mytrello.tui.snapshot import card_reference

CARD_PARAM = "card"
LABELS_PARAM = "labels"
MARKS = {True: "✓", False: " "}


@dataclass(frozen=True)
class ActionInfo:
    """How an action is offered: name, panel title, shortcut, search words."""

    name: str
    title: str
    shortcut: str | None = None
    search: str = ""

    @property
    def search_text(self) -> str:
        """Everything the command line filters by."""
        return f"{self.name} {self.title} {self.search}"


class TuiAction(ABC):
    """Command: one command of a TUI screen, shown in the panel and command line."""

    def __init__(self, info: ActionInfo) -> None:
        self._info = info

    @property
    def info(self) -> ActionInfo:
        """How the action is offered."""
        return self._info

    @abstractmethod
    async def run(self, context: ActionContext) -> None:
        """Carry out the action; asks the human through the context's prompts."""

    def offered(self, _board: BoardAccess) -> "TuiAction | None":
        """The action as the panel offers it now; None hides it from the panel."""
        return self


class RetitledAction(TuiAction):
    """Decorator: the same action under another panel title (`… 1/3`)."""

    def __init__(self, action: TuiAction, title: str) -> None:
        super().__init__(replace(action.info, title=title))
        self._action = action

    @override
    async def run(self, context: ActionContext) -> None:
        await self._action.run(context)


@dataclass(frozen=True)
class RegistryOptions:
    """How the TUI runs a registry command: confirm first, follow the card after."""

    title: str = ""
    needs_confirmation: bool = False
    follows_card: bool = False


class RegistryAction(TuiAction):
    """Command: collects the parameters of a registry command, then runs it."""

    def __init__(
        self, spec: CommandSpec, collectors: Collectors, options: RegistryOptions
    ) -> None:
        title = options.title or spec.name
        search = " ".join([*spec.aliases, spec.help])
        super().__init__(ActionInfo(spec.name, title, spec.shortcut, search))
        self._spec = spec
        self._collectors = collectors
        self._options = options

    @override
    async def run(self, context: ActionContext) -> None:
        values = await collect_values(self._spec, self._collectors, context)
        if values is None:
            return
        if not await self._is_confirmed(context, values.values()):
            return
        context.board.run(self._spec.name, Arguments(values))
        if self._options.follows_card and CARD_PARAM in values:
            context.view.follow(str(values[CARD_PARAM]))

    async def _is_confirmed(
        self, context: ActionContext, values: Iterable[ArgumentValue]
    ) -> bool:
        if not self._options.needs_confirmation:
            return True
        shown = " ".join(str(value) for value in values)
        return await context.prompts.confirm(f"{self._spec.name} {shown}?")


type Operation = Callable[[ActionContext], Awaitable[None]]


class ViewAction(TuiAction):
    """Command: an operation of the view itself (open, search, filter, quit …)."""

    def __init__(self, info: ActionInfo, operation: Operation) -> None:
        super().__init__(info)
        self._operation = operation

    @override
    async def run(self, context: ActionContext) -> None:
        await self._operation(context)


class MenuAction(TuiAction):
    """Command: offers a group of actions in a picker and runs the chosen one."""

    def __init__(self, info: ActionInfo, actions: Sequence[TuiAction]) -> None:
        super().__init__(info)
        self._actions = tuple(actions)

    @property
    def members(self) -> tuple[TuiAction, ...]:
        """The actions offered by the menu."""
        return self._actions

    @override
    async def run(self, context: ActionContext) -> None:
        choices = [Choice(action.info.title, action) for action in self._actions]
        chosen = await context.prompts.pick(self.info.title, choices)
        if chosen is None:
            return
        await chosen.run(context)


class SwitchAction(TuiAction):
    """Command: runs one of two registry commands, depending on the selected card."""

    def __init__(
        self,
        info: ActionInfo,
        commands: Mapping[bool, str],
        test: Callable[[Card], bool],
    ) -> None:
        super().__init__(info)
        self._commands = commands
        self._test = test

    @override
    async def run(self, context: ActionContext) -> None:
        card = context.board.selected_card()
        if card is None:
            context.prompts.tell(NO_CARD)
            return
        arguments = Arguments({CARD_PARAM: card_reference(card)})
        context.board.run(self._commands[self._test(card)], arguments)


class LabelToggleAction(TuiAction):
    """Command: picker over the labels (marked if on the card); toggles the chosen."""

    def __init__(self, info: ActionInfo, commands: Mapping[bool, str]) -> None:
        super().__init__(info)
        self._commands = commands

    @override
    async def run(self, context: ActionContext) -> None:
        card = context.board.selected_card()
        if card is None:
            context.prompts.tell(NO_CARD)
            return
        label = await context.prompts.pick(
            self.info.title, _label_choices(card, context)
        )
        if label is None:
            return
        arguments = Arguments(
            {CARD_PARAM: card_reference(card), LABELS_PARAM: (label,)}
        )
        context.board.run(self._commands[label in card.labels], arguments)


def _label_choices(card: Card, context: ActionContext) -> list[Choice[str]]:
    names = list(context.board.snapshot.settings.labels)
    names.extend(label for label in card.labels if label not in names)
    return [Choice(f"{MARKS[name in card.labels]} {name}", name) for name in names]
