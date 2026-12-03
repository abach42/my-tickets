"""The command panel: every command of a screen with its shortcut (05 §5.1)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from rich.text import Text

from mytrello.tui.actions import TuiAction
from mytrello.tui.context import BoardAccess
from mytrello.tui.keys import display_key, display_pair

CELL_WIDTH = 36
KEY_WIDTH = 10
HEADER = "─ Commands "
KEY_STYLE = "bold cyan"


@dataclass(frozen=True)
class PanelEntry:
    """One cell of the panel: the key(s) and what they do."""

    keys: str
    title: str


def panel_columns(width: int) -> int:
    """Number of panel columns that fit the width (3 at 110 columns)."""
    return max(1, width // CELL_WIDTH)


def render_panel(entries: Sequence[PanelEntry], width: int) -> list[Text]:
    """The header line and the entries row by row, left to right."""
    count = panel_columns(width)
    cell = width // count
    header = Text(HEADER + "─" * max(width - len(HEADER), 0))
    rows = [entries[start : start + count] for start in range(0, len(entries), count)]
    return [header, *(_row(row, cell) for row in rows)]


def _row(entries: Sequence[PanelEntry], cell: int) -> Text:
    return Text.assemble(*(_cell(entry, cell) for entry in entries))


def _cell(entry: PanelEntry, cell: int) -> Text:
    text = Text(" ")
    text.append(entry.keys.ljust(KEY_WIDTH - 1), KEY_STYLE)
    text.append(" ")
    text.append(entry.title)
    text.truncate(cell, pad=True)
    return text


@dataclass(frozen=True)
class KeyPair:
    """Two actions shown as one panel entry (`Shift+←→ Move card to next lane`)."""

    first: str
    second: str
    title: str


def panel_entries(
    actions: Sequence[TuiAction], pairs: Sequence[KeyPair]
) -> list[PanelEntry]:
    """Panel entries of all actions with a shortcut, in order; pairs merged."""
    shortcuts = {action.info.name: action.info.shortcut for action in actions}
    seconds = {pair.second for pair in pairs if shortcuts.get(pair.second)}
    firsts = {pair.first: pair for pair in pairs if pair.second in seconds}
    entries: list[PanelEntry] = []
    for action in actions:
        if action.info.shortcut is None or action.info.name in seconds:
            continue
        entries.append(_entry(action, firsts.get(action.info.name), shortcuts))
    return entries


def _entry(
    action: TuiAction, pair: KeyPair | None, shortcuts: Mapping[str, str | None]
) -> PanelEntry:
    first = str(action.info.shortcut)
    if pair is None:
        return PanelEntry(display_key(first), action.info.title)
    return PanelEntry(display_pair(first, str(shortcuts[pair.second])), pair.title)


def offered_actions(
    actions: Sequence[TuiAction], board: BoardAccess
) -> list[TuiAction]:
    """The actions as the panel offers them now (hidden ones left out)."""
    offers = [action.offered(board) for action in actions]
    return [offer for offer in offers if offer is not None]
