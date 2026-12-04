"""The actions of the board view: registry commands, composites and view operations.

Panel and command line are generated from this list (05 §5.5); the TUI only adds
short panel titles, the panel order of 05 §5.3 and how each command is run.
"""

from collections.abc import Sequence

from mytrello.core.registry import CommandRegistry, CommandSpec, Screen, Surface
from mytrello.tui.actions import (
    ActionInfo,
    MenuAction,
    RegistryAction,
    RegistryOptions,
    TuiAction,
    ViewAction,
)
from mytrello.tui.ai_actions import UNDO_LAST
from mytrello.tui.collectors import Collectors
from mytrello.tui.composites import label_toggle, urgent_switch
from mytrello.tui.context import UndoAccess
from mytrello.tui.copilot_actions import (
    ACCEPT,
    NEXT,
    REJECT,
    board_scope,
    copilot_actions,
)
from mytrello.tui.panel import KeyPair
from mytrello.tui.restore_action import RESTORE, RestoreDeletedAction
from mytrello.tui.view_actions import (
    ai_tasks,
    clear_filter,
    command_line,
    filter_by_label,
    open_card,
    quit_app,
    reload,
    search_cards,
)

VIEW_ACTIONS = (
    ViewAction(ActionInfo("Card: Open", "Open card", "enter", "open"), open_card),
    ViewAction(
        ActionInfo("Card: Search…", "Search cards…", "slash", "search find suchen"),
        search_cards,
    ),
    ViewAction(
        ActionInfo("Board: Filter by label…", "Filter by label…", "f", "filter"),
        filter_by_label,
    ),
    ViewAction(
        ActionInfo("Board: Clear filter", "Clear filter", "escape", "filter"),
        clear_filter,
    ),
    ViewAction(
        ActionInfo(
            "Card: AI tasks / questions…",
            "Open AI tasks / questions",
            "t",
            "ai ki tasks questions fragen aufgaben",
        ),
        ai_tasks,
    ),
    ViewAction(
        ActionInfo("Board: Reload", "Reload", "f5", "refresh neu laden"), reload
    ),
    ViewAction(ActionInfo("App: Quit", "Quit", "q", "exit beenden"), quit_app),
    ViewAction(
        ActionInfo("App: Command line", "Command line", "ctrl+p", "palette befehl"),
        command_line,
    ),
)
PANEL_TITLES = {
    "Card: New": "New card",
    "Card: Rename": "Rename card",
    "Card: Delete": "Delete card",
    "Card: Add note": "Comment",
    "Card: Ask AI": "Comment to AI",
    "Card: Move to top": "Move card to top",
    "Card: Move to bottom": "Move card to bottom",
    "Lane: New": "New lane",
    "Lane: Rename": "Rename lane",
    "Lane: Edit meaning": "Edit lane meaning",
    "Lane: Collapse / expand": "Collapse / expand lane",
    "Lane: Delete": "Delete lane",
    "Lane: Set AI autonomy…": "Lane AI autonomy…",
    "Board: Edit description": "Edit board description",
    "Board: Set minimum column width": "Minimum column width",
    "Board: Check": "Check board",
}
PAIRS = (
    KeyPair("Card: Move left", "Card: Move right", "Move card to next lane"),
    KeyPair("Card: Move up", "Card: Move down", "Move card up / down"),
    KeyPair("Lane: Move left", "Lane: Move right", "Move lane left / right"),
)
CONFIRMED = frozenset({"Card: Delete", "Lane: Delete", "Board: Delete label"})
FOLLOWING = frozenset({"Card: Move left", "Card: Move right", "Card: Move to lane…"})
LABEL_COMMANDS = (
    "Board: Define label",
    "Board: Rename label",
    "Board: Recolor label",
    "Board: Delete label",
)
PANEL_ORDER = (
    "Card: Open",
    "Card: Move to lane…",
    "Card: Move left",
    "Card: New",
    "Card: Mark done",
    "Card: Move up",
    "Card: Rename",
    "Card: Set pending",
    "Card: Move to top",
    "Card: Labels…",
    "Card: Urgent on / off",
    "Card: Move to bottom",
    "Card: Delete",
    "Card: Search…",
    "Card: AI tasks / questions…",
    "Board: Filter by label…",
    "Board: Clear filter",
    "App: Command line",
    "Lane: New",
    "Lane: Rename",
    "Lane: Move left",
    "Lane: Edit meaning",
    "Lane: Collapse / expand",
    "Lane: Delete",
    "Board: Edit labels…",
    "Board: Edit description",
    "Board: Set minimum column width",
    "Board: Reload",
    "Board: Check",
    "App: Quit",
    "Card: Ask AI",
    ACCEPT.name,
    REJECT.name,
    NEXT.name,
    UNDO_LAST.name,
    "Lane: Set AI autonomy…",
)


def board_actions(
    registry: CommandRegistry, collectors: Collectors, trash: UndoAccess
) -> list[TuiAction]:
    """Every action of the board view, in panel order; `trash` holds deleted cards."""
    registered = [
        _registry_action(spec, collectors)
        for spec in registry.for_screen(Screen.BOARD)
        if Surface.TUI in spec.surfaces
    ]
    by_name = {action.info.name: action for action in registered}
    composites = _composites([by_name[name] for name in LABEL_COMMANDS])
    copilot = copilot_actions(board_scope)
    restore = RestoreDeletedAction(RESTORE, trash)
    return _in_panel_order([*VIEW_ACTIONS, *composites, *registered, restore, *copilot])


def panel_title(spec: CommandSpec) -> str:
    """Short title of a registry command in the panel."""
    return PANEL_TITLES.get(spec.name, spec.name.split(": ", 1)[-1])


def _registry_action(spec: CommandSpec, collectors: Collectors) -> RegistryAction:
    options = RegistryOptions(
        title=panel_title(spec),
        needs_confirmation=spec.name in CONFIRMED,
        follows_card=spec.name in FOLLOWING,
    )
    return RegistryAction(spec, collectors, options)


def _composites(label_commands: Sequence[TuiAction]) -> list[TuiAction]:
    edit = ActionInfo(
        "Board: Edit labels…", "Edit labels (board)", "g", "labels etiketten"
    )
    return [label_toggle(), urgent_switch(), MenuAction(edit, label_commands)]


def _in_panel_order(actions: Sequence[TuiAction]) -> list[TuiAction]:
    return in_order(actions, PANEL_ORDER)


def in_order(actions: Sequence[TuiAction], order: Sequence[str]) -> list[TuiAction]:
    """The actions sorted by the order of their names; unknown names last."""
    position = {name: index for index, name in enumerate(order)}
    last = len(order)
    return sorted(actions, key=lambda action: position.get(action.info.name, last))
