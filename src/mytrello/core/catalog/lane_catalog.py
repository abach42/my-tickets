"""Registry entries of the lane commands (01 §1.5)."""

from mytrello.core.catalog.params import BOARD_SCREEN, LANE, NAME, TEXT, TUI_ONLY
from mytrello.core.commands.lane_commands import (
    DeleteLane,
    EditLaneMeaning,
    MoveLane,
    NewLane,
    RenameLane,
    SetLaneAutonomy,
    ToggleLaneCollapse,
)
from mytrello.core.registry import CliBinding, CommandSpec, Param, ParamKind
from mytrello.domain.actor import HUMAN_ONLY
from mytrello.domain.lane import Autonomy, Side


def _move(side: Side) -> CommandSpec:
    direction = side.name.lower()
    return CommandSpec(
        name=f"Lane: Move {direction}",
        help=f"Move the lane one position to the {direction}; fixed lanes stay last.",
        build=lambda arguments: MoveLane(arguments.text("lane"), side),
        params=(LANE,),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("lane", "spalte", "verschieben"),
        shortcut=f"alt+{direction}",
    )


LANE_COMMANDS = (
    CommandSpec(
        name="Lane: New",
        help="Create a lane before Pending.",
        build=lambda arguments: NewLane(
            arguments.text("name"), arguments.optional_text("text")
        ),
        params=(NAME, Param("text", ParamKind.TEXT, "meaning", is_required=False)),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("lane", "column", "spalte", "neu"),
        shortcut="alt+n",
    ),
    CommandSpec(
        name="Lane: Rename",
        help="Rename the lane; not allowed for Pending and Done.",
        build=lambda arguments: RenameLane(
            arguments.text("lane"), arguments.text("name")
        ),
        params=(LANE, NAME),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("lane", "spalte", "umbenennen"),
        shortcut="alt+r",
    ),
    _move(Side.LEFT),
    _move(Side.RIGHT),
    CommandSpec(
        name="Lane: Collapse / expand",
        help="Show the lane as a narrow strip, or expand it again.",
        build=lambda arguments: ToggleLaneCollapse(arguments.text("lane")),
        params=(LANE,),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("collapse", "expand", "einklappen", "ausklappen"),
        shortcut="alt+c",
    ),
    CommandSpec(
        name="Lane: Delete",
        help="Delete an empty lane; not allowed for Pending and Done.",
        build=lambda arguments: DeleteLane(arguments.text("lane")),
        params=(LANE,),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        actors=HUMAN_ONLY,
        aliases=("lane", "spalte", "löschen"),
        shortcut="alt+x",
    ),
    CommandSpec(
        name="Lane: Edit meaning",
        help="Replace the lane meaning, the lane's contract for the AI.",
        build=lambda arguments: EditLaneMeaning(
            arguments.text("lane"), arguments.text("text")
        ),
        params=(LANE, TEXT),
        screens=BOARD_SCREEN,
        aliases=("meaning", "bedeutung", "beschreibung"),
        shortcut="alt+m",
        cli=CliBinding("lane-meaning"),
    ),
    CommandSpec(
        name="Lane: Set AI autonomy…",
        help="How far the AI may go in this lane: act, propose or none.",
        build=lambda arguments: SetLaneAutonomy(
            arguments.text("lane"), arguments.choice("autonomy", Autonomy)
        ),
        params=(
            LANE,
            Param("autonomy", ParamKind.CHOICE, "AI autonomy", choices=tuple(Autonomy)),
        ),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("autonomy", "ai", "ki", "autonomie"),
        shortcut="alt+a",
    ),
)
