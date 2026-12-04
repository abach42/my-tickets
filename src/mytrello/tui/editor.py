"""Multi-line editor overlays with Markdown highlighting (05 §5.6, D-59)."""

from typing import ClassVar

from textual import work
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Label, TextArea

from mytrello.tui.overlays import HINT_CLASS, ConfirmOverlay

EDITOR_ID = "editor"
COMMENT_EDITOR_ID = "comment-editor"
LANGUAGE = "markdown"
DISCARD_QUESTION = "Discard your changes?"


class TextEditorOverlay(ModalScreen[str | None]):
    """Template: a Markdown text area; Esc cancels and asks first if the text changed.

    Subclasses bind the save key and name the frame (its size comes from the CSS).
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel", priority=True),
    ]

    FRAME_ID = EDITOR_ID
    HINT = ""

    def __init__(self, prompt: str, value: str) -> None:
        super().__init__()
        self._prompt = prompt
        self._value = value

    def compose(self) -> ComposeResult:
        """Prompt, text area and key hint."""
        with Vertical(id=self.FRAME_ID):
            yield Label(self._prompt)
            yield TextArea(self._value, language=LANGUAGE, soft_wrap=True)
            yield Label(self.HINT, classes=HINT_CLASS)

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


class EditorOverlay(TextEditorOverlay):
    """The full-screen editor (descriptions, lane meanings); Ctrl+S saves."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("ctrl+s", "save", "Save", priority=True),
    ]

    HINT = "Ctrl+S save · Esc cancel"


class CommentEditorOverlay(TextEditorOverlay):
    """A small editor docked at the bottom, over the command panel (D-59).

    The card and its worklog stay visible above it while the human writes.
    Ctrl+Enter saves; Windows Terminal sends it as Ctrl+J.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("ctrl+enter,ctrl+j", "save", "Save", priority=True),
    ]

    FRAME_ID = COMMENT_EDITOR_ID
    HINT = "Ctrl+Enter save · Esc cancel"
