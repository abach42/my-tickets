"""`screen.txt`: what the human sees, as plain text with a focus header (07 §7.3)."""

from collections.abc import Sequence
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Protocol

from rich.text import Text

from mytrello.session.bridge import SessionBridge

RULE = "----"
NONE = "none"
LINE_END = "\n"


@dataclass(frozen=True)
class Focus:
    """The header of `screen.txt`: view and what is selected, open and filtered."""

    view: str
    board: Path
    selected_lane: str
    selected_card: str = ""
    open_card: str = ""
    filter: str = ""
    editor: str = ""
    ai_cursor: str = ""


def screen_text(focus: Focus, lines: Sequence[Text]) -> str:
    """Header, rule, and the screen lines without colors and trailing blanks."""
    header = [
        f"{field.name}: {getattr(focus, field.name) or NONE}" for field in fields(focus)
    ]
    body = [line.plain.rstrip() for line in lines]
    return LINE_END.join([*header, RULE, *body]) + LINE_END


class SharedView(Protocol):
    """A view the AI reads (`screen.txt`) and changes (its actions)."""

    def screen_text(self) -> str:
        """The view as `screen.txt`."""
        ...

    def reload(self) -> None:
        """Read the board from disk again and redraw."""
        ...


class ScreenPublisher:
    """Writes `screen.txt` when what the human sees has changed.

    Called every 200 ms; unchanged screens are not written again, so a burst of
    changes ends in one write (debounce).
    """

    def __init__(self, bridge: SessionBridge) -> None:
        self._bridge = bridge
        self._view: SharedView | None = None
        self._last = ""

    @property
    def view(self) -> SharedView | None:
        """The view the human looks at now."""
        return self._view

    def show(self, view: SharedView) -> None:
        """The view the human looks at now."""
        self._view = view

    def publish(self) -> None:
        """Write the screen if it changed since the last write."""
        if self._view is None:
            return
        text = self._view.screen_text()
        if text == self._last:
            return
        self._last = text
        self._bridge.publish_screen(text)
