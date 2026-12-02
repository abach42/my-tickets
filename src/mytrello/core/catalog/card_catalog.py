"""Registry entries of the card commands (02 §2.6)."""

from mytrello.core.catalog.params import (
    BOARD_SCREEN,
    BOTH_SCREENS,
    CARD,
    CARD_SCREEN,
    LABELS,
    LANE,
    TEXT,
    TITLE,
    TOP,
    TUI_ONLY,
)
from mytrello.core.commands.card_fields import ChangeLabels, EditDescription
from mytrello.core.commands.card_place import (
    DeleteCard,
    MoveCard,
    MoveCardSideways,
    NewCard,
    NewCardOptions,
    RenameCard,
)
from mytrello.core.commands.card_rank import RankCard, SetUrgent
from mytrello.core.commands.queries import OpenCardFile
from mytrello.core.registry import Arguments, CliBinding, CommandSpec, Param, ParamKind
from mytrello.domain.actor import HUMAN_ONLY
from mytrello.domain.lane import DONE, PENDING, Side
from mytrello.domain.ranking import RankMove


def _new_card(arguments: Arguments) -> NewCard:
    options = NewCardOptions(
        labels=arguments.items("labels"),
        is_urgent=arguments.flag("urgent"),
        is_at_top=arguments.flag("top"),
        description=arguments.optional_text("description"),
    )
    return NewCard(arguments.text("title"), arguments.text("lane"), options)


def _rank(move: RankMove) -> CommandSpec:
    shortcuts = {
        RankMove.UP: "shift+up",
        RankMove.DOWN: "shift+down",
        RankMove.TOP: "shift+home",
        RankMove.BOTTOM: "shift+end",
    }
    names = {
        RankMove.UP: "up",
        RankMove.DOWN: "down",
        RankMove.TOP: "to top",
        RankMove.BOTTOM: "to bottom",
    }
    return CommandSpec(
        name=f"Card: Move {names[move]}",
        help=f"Move the card {names[move]} within its lane.",
        build=lambda arguments: RankCard(arguments.text("card"), move),
        params=(CARD,),
        screens=BOARD_SCREEN,
        aliases=("rank", "order", "sortieren", "reihenfolge"),
        shortcut=shortcuts[move],
        cli=CliBinding("rank", str(move)),
    )


def _sideways(side: Side) -> CommandSpec:
    direction = side.name.lower()
    return CommandSpec(
        name=f"Card: Move {direction}",
        help=f"Move the card to the lane on the {direction}.",
        build=lambda arguments: MoveCardSideways(arguments.text("card"), side),
        params=(CARD,),
        screens=BOTH_SCREENS,
        surfaces=TUI_ONLY,
        aliases=("next lane", "verschieben"),
        shortcut=f"shift+{direction}",
    )


NEW_CARD_OPTIONS = (("lane", "lane"), ("labels", "label"), ("description", "desc"))
SHORTCUT_MOVES = {
    DONE: ("Card: Mark done", "d", ("done", "erledigt", "fertig")),
    PENDING: ("Card: Set pending", "p", ("pending", "wiedervorlage", "warten")),
}


def _shortcut_move(lane: str) -> CommandSpec:
    name, shortcut, aliases = SHORTCUT_MOVES[lane]
    return CommandSpec(
        name=name,
        help=f"Move the card to {lane}.",
        build=lambda arguments: MoveCard(arguments.text("card"), lane),
        params=(CARD,),
        screens=BOTH_SCREENS,
        surfaces=TUI_ONLY,
        aliases=aliases,
        shortcut=shortcut,
    )


def _labels(name: str, sign: str) -> CommandSpec:
    def build(arguments: Arguments) -> ChangeLabels:
        labels = arguments.items("labels")
        if sign == "+":
            return ChangeLabels(arguments.text("card"), added=labels)
        return ChangeLabels(arguments.text("card"), removed=labels)

    return CommandSpec(
        name=name,
        help=f"{name.removeprefix('Card: ')} on the card.",
        build=build,
        params=(CARD, LABELS),
        screens=BOTH_SCREENS,
        aliases=("label", "tag", "etikett"),
        cli=CliBinding("label", sign, is_prefix=True),
    )


def _urgent(name: str, is_urgent: bool) -> CommandSpec:
    value = {True: "on", False: "off"}[is_urgent]
    return CommandSpec(
        name=name,
        help="Urgent cards are shown first; marking moves the card to the top.",
        build=lambda arguments: SetUrgent(arguments.text("card"), is_urgent),
        params=(CARD,),
        screens=BOTH_SCREENS,
        aliases=("urgent", "sofort", "dringend", "priority"),
        cli=CliBinding("urgent", value),
    )


CARD_COMMANDS = (
    CommandSpec(
        name="Card: New",
        help="Create a card at the bottom of a lane.",
        build=_new_card,
        params=(
            TITLE,
            LANE,
            Param("labels", ParamKind.LABELS, "label names", is_required=False),
            Param("urgent", ParamKind.FLAG, "mark urgent", is_required=False),
            TOP,
            Param("description", ParamKind.TEXT, "description", is_required=False),
        ),
        screens=BOARD_SCREEN,
        aliases=("new", "create", "add", "neu", "anlegen", "karte"),
        shortcut="n",
        cli=CliBinding("new", options=NEW_CARD_OPTIONS),
    ),
    CommandSpec(
        name="Card: Rename",
        help="Give the card a new title.",
        build=lambda arguments: RenameCard(
            arguments.text("card"), arguments.text("title")
        ),
        params=(CARD, TITLE),
        screens=BOTH_SCREENS,
        aliases=("rename", "title", "umbenennen", "titel"),
        shortcut="r",
        cli=CliBinding("rename"),
    ),
    CommandSpec(
        name="Card: Move to lane…",
        help="Move the card to another lane, at the bottom.",
        build=lambda arguments: MoveCard(
            arguments.text("card"), arguments.text("lane"), arguments.flag("top")
        ),
        params=(CARD, LANE, TOP),
        screens=BOTH_SCREENS,
        aliases=("move", "lane", "bewegen", "verschieben"),
        shortcut="m",
        cli=CliBinding("move"),
    ),
    _sideways(Side.LEFT),
    _sideways(Side.RIGHT),
    *(_rank(move) for move in RankMove),
    _shortcut_move(DONE),
    _shortcut_move(PENDING),
    _labels("Card: Add label", "+"),
    _labels("Card: Remove label", "-"),
    _urgent("Card: Mark urgent", is_urgent=True),
    _urgent("Card: Clear urgent", is_urgent=False),
    CommandSpec(
        name="Card: Edit description",
        help="Replace the description of the card.",
        build=lambda arguments: EditDescription(
            arguments.text("card"), arguments.text("text")
        ),
        params=(CARD, TEXT),
        screens=CARD_SCREEN,
        aliases=("description", "edit", "beschreibung", "bearbeiten"),
        shortcut="e",
        cli=CliBinding("desc"),
    ),
    CommandSpec(
        name="Card: Open file",
        help="Open the card's YAML file in the default application (for repairs).",
        build=lambda arguments: OpenCardFile(arguments.text("card")),
        params=(CARD,),
        screens=CARD_SCREEN,
        surfaces=TUI_ONLY,
        aliases=("file", "yaml", "datei", "öffnen"),
        shortcut="f",
    ),
    CommandSpec(
        name="Card: Delete",
        help="Delete the card file, after confirmation.",
        build=lambda arguments: DeleteCard(arguments.text("card")),
        params=(CARD,),
        screens=BOTH_SCREENS,
        surfaces=TUI_ONLY,
        actors=HUMAN_ONLY,
        aliases=("delete", "remove", "löschen", "entfernen"),
        shortcut="x",
    ),
)
