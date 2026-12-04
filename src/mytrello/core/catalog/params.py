"""Parameters shared by several registry entries, and common entry settings."""

from mytrello.core.registry import Param, ParamKind, Screen, Surface

CARD = Param("card", ParamKind.CARD, "card id, or exact title")
LANE = Param("lane", ParamKind.LANE, "lane name")
TITLE = Param("title", ParamKind.TITLE, "card title")
TEXT = Param("text", ParamKind.TEXT, "text; '-' reads it from stdin")
COMMENT = Param("text", ParamKind.COMMENT, "text; '-' reads it from stdin")
LABELS = Param("labels", ParamKind.LABELS, "label names")
ENTRY = Param("no", ParamKind.ENTRY, "worklog entry number")
TOP = Param("top", ParamKind.FLAG, "place at the top", is_required=False)
NAME = Param("name", ParamKind.NAME, "new name")
LABEL = Param("label", ParamKind.LABEL, "label name")

BOTH_SCREENS = frozenset(Screen)
BOARD_SCREEN = frozenset({Screen.BOARD})
CARD_SCREEN = frozenset({Screen.CARD})
NO_SCREEN: frozenset[Screen] = frozenset()
BOTH_SURFACES = frozenset(Surface)
TUI_ONLY = frozenset({Surface.TUI})
CLI_ONLY = frozenset({Surface.CLI})
