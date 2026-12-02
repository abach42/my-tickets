"""Full-width multi-line editor overlay with Markdown highlighting (05 §5.6)."""

from typing import ClassVar

from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Label, TextArea

from mytrello.tui.overlays import HINT_CLASS, ConfirmOverlay

EDITOR_ID = "editor"
LANGUAGE = "markdown"
DISCARD_QUESTION = "Discard your changes?"


class EditorOverlay(ModalScreen[str | None]):
    """Ctrl+S saves, Esc cancels and asks first if the text was changed."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("ctrl+s", "save", "Save", priority=True),
        Binding("escape", "cancel", "Cancel", priority=True),
    ]

    def __init__(self, prompt: str, value: str) -> None:
        super().__init__()
        self._prompt = prompt
        self._value = value

    def compose(self) -> ComposeResult:
        """Prompt, text area and key hint."""
        with Vertical(id=EDITOR_ID):
            yield Label(self._prompt)
            yield TextArea(self._value, language=LANGUAGE, soft_wrap=True)
            yield Label("Ctrl+S save · Esc cancel", classes=HINT_CLASS)

    def on_mount(self) -> None:
        """Start typing right away."""
        self.query_one(TextArea).focus()

    def action_save(self) -> None:
        """Return the text."""
        self.dismiss(self.query_one(TextArea).text)

    @work
    async def action_cancel(self) -> None:
        """Return nothing; asks before discarding changes."""
        if self.query_one(TextArea).text == self._value:
            self.dismiss(None)
            return
        if not await self.app.push_screen_wait(ConfirmOverlay(DISCARD_QUESTION)):
            return
        self.dismiss(None)
