"""Registry entries of the board commands: init, check, labels, settings."""

from mytrello.core.catalog.params import (
    BOARD_SCREEN,
    CLI_ONLY,
    LABEL,
    TEXT,
    TUI_ONLY,
)
from mytrello.core.commands.board_commands import (
    EditBoardDescription,
    FixDuplicateIds,
    InitBoard,
    SetMinColumnWidth,
)
from mytrello.core.commands.label_commands import (
    DefineLabel,
    DeleteLabel,
    RecolorLabel,
    RenameLabel,
)
from mytrello.core.commands.queries import CheckBoard
from mytrello.core.registry import CliBinding, CommandSpec, Param, ParamKind
from mytrello.domain.actor import HUMAN_ONLY
from mytrello.domain.settings import LabelColor

COLOR = Param("color", ParamKind.CHOICE, "label color", choices=tuple(LabelColor))
NEW_LABEL = Param("label", ParamKind.NAME, "new label name")
LABEL_ALIASES = ("labels", "edit labels", "etiketten")

BOARD_COMMANDS = (
    CommandSpec(
        name="Board: Init",
        help="Create a board, or add what is missing; never overwrites.",
        build=lambda arguments: InitBoard(arguments.items("lanes")),
        params=(Param("lanes", ParamKind.LABELS, "lane names", is_required=False),),
        surfaces=CLI_ONLY,
        aliases=("init", "initialise", "anlegen"),
        cli=CliBinding("init"),
    ),
    CommandSpec(
        name="Board: Check",
        help="Report unparsable files, nested directories, duplicates, labels.",
        build=lambda _arguments: CheckBoard(),
        screens=BOARD_SCREEN,
        aliases=("check", "problems", "prüfen", "fehler"),
        shortcut="k",
        cli=CliBinding("check"),
    ),
    CommandSpec(
        name="Board: Fix duplicate ids",
        help="Give the newer card of every duplicate id a new id.",
        build=lambda _arguments: FixDuplicateIds(),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("duplicate", "id", "repair", "reparieren"),
    ),
    CommandSpec(
        name="Board: Define label",
        help="Define a new label with a color.",
        build=lambda arguments: DefineLabel(
            arguments.text("label"), arguments.text("color")
        ),
        params=(NEW_LABEL, COLOR),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=LABEL_ALIASES,
    ),
    CommandSpec(
        name="Board: Rename label",
        help="Rename a label on the board and on all cards.",
        build=lambda arguments: RenameLabel(
            arguments.text("label"), arguments.text("name")
        ),
        params=(LABEL, Param("name", ParamKind.NAME, "new label name")),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=LABEL_ALIASES,
    ),
    CommandSpec(
        name="Board: Recolor label",
        help="Change the color of a label.",
        build=lambda arguments: RecolorLabel(
            arguments.text("label"), arguments.text("color")
        ),
        params=(LABEL, COLOR),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=LABEL_ALIASES,
    ),
    CommandSpec(
        name="Board: Delete label",
        help="Delete a label from the board and all cards, after confirmation.",
        build=lambda arguments: DeleteLabel(arguments.text("label")),
        params=(LABEL,),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        actors=HUMAN_ONLY,
        aliases=LABEL_ALIASES,
    ),
    CommandSpec(
        name="Board: Edit description",
        help="Replace the board description printed by `mt context`.",
        build=lambda arguments: EditBoardDescription(arguments.text("text")),
        params=(TEXT,),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("description", "board", "beschreibung"),
        shortcut="b",
    ),
    CommandSpec(
        name="Board: Set minimum column width",
        help="Lanes never get narrower than this (at least 16).",
        build=lambda arguments: SetMinColumnWidth(arguments.number("width")),
        params=(Param("width", ParamKind.NUMBER, "minimum column width"),),
        screens=BOARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("width", "column", "breite", "spaltenbreite"),
        shortcut="w",
    ),
)
