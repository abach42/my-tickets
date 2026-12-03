"""The actions of the card view: registry commands of the card screen and composites.

Panel and command line are generated from this list (05 §5.4, §5.5).
"""

from collections.abc import Sequence

from mytrello.core.registry import CommandRegistry, Screen, Surface
from mytrello.tui.actions import (
    ActionInfo,
    RegistryAction,
    RegistryOptions,
    TuiAction,
    ViewAction,
)
from mytrello.tui.ai_actions import SUMMON, UNDO_LAST
from mytrello.tui.board_actions import CONFIRMED, in_order, panel_title
from mytrello.tui.collectors import Collectors
from mytrello.tui.composites import label_toggle, task_state, urgent_switch
from mytrello.tui.copilot_actions import (
    ACCEPT,
    NEXT,
    REJECT,
    card_scope,
    copilot_actions,
)
from mytrello.tui.panel import PanelEntry
from mytrello.tui.view_actions import command_line

COMMAND_LINE = "App: Command line"
BACK = ActionInfo("Card: Back to board", "Back to board", "escape", "back zurück")
SCROLL_HINTS = (
    PanelEntry("↑↓ PgUp/Dn", "Scroll"),
    PanelEntry("Home/End", "Top / bottom"),
)
PANEL_ORDER = (
    "Card: Ask AI",
    "Card: AI comment state…",
    "Card: Add note",
    "Card: Edit description",
    "Card: Rename",
    "Card: Move to lane…",
    "Card: Mark done",
    "Card: Set pending",
    "Card: Move left",
    "Card: Urgent on / off",
    "Card: Labels…",
    "Card: Delete",
    "Card: Open file",
    COMMAND_LINE,
    BACK.name,
    SUMMON.name,
    ACCEPT.name,
    REJECT.name,
    NEXT.name,
    UNDO_LAST.name,
)


def card_actions(registry: CommandRegistry, collectors: Collectors) -> list[TuiAction]:
    """Every action of the card view except *Back to board*, in panel order."""
    registered = [
        RegistryAction(spec, collectors, _options(spec.name, panel_title(spec)))
        for spec in registry.for_screen(Screen.CARD)
        if Surface.TUI in spec.surfaces
    ]
    composites = [task_state(), urgent_switch(), label_toggle()]
    line = ViewAction(
        ActionInfo(COMMAND_LINE, "Command line", "ctrl+p", "palette befehl"),
        command_line,
    )
    copilot = copilot_actions(card_scope)
    return in_order([*registered, *composites, line, *copilot], PANEL_ORDER)


def with_scroll_hints(entries: Sequence[PanelEntry]) -> list[PanelEntry]:
    """The panel entries with the scroll keys placed before *Command line*."""
    titles = [entry.title for entry in entries]
    position = len(entries)
    if "Command line" in titles:
        position = titles.index("Command line")
    return [*entries[:position], *SCROLL_HINTS, *entries[position:]]


def _options(name: str, title: str) -> RegistryOptions:
    return RegistryOptions(title=title, needs_confirmation=name in CONFIRMED)
