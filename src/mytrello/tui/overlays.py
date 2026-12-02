"""Modal overlays: single-line input, yes/no question, message list (05 §5.2, §5.6)."""

from collections.abc import Sequence
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Input, Label, Static

OVERLAY_ID = "overlay"
HINT_CLASS = "hint"


class InputOverlay(ModalScreen[str | None]):
    """Single-line input: Enter confirms, Esc cancels."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, prompt: str, value: str) -> None:
        super().__init__()
        self._prompt = prompt
        self._value = value

    def compose(self) -> ComposeResult:
        """Prompt, input field and key hint."""
        with Vertical(id=OVERLAY_ID):
            yield Label(self._prompt)
            yield Input(self._value, select_on_focus=False)
            yield Label("Enter confirm · Esc cancel", classes=HINT_CLASS)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter: return the text."""
        event.stop()
        self.dismiss(event.value)

    def action_cancel(self) -> None:
        """Esc: return nothing."""
        self.dismiss(None)


class ConfirmOverlay(ModalScreen[bool]):
    """Yes/no question: y or Enter is yes, n or Esc is no."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y,enter", "answer(True)", "Yes"),
        Binding("n,escape", "answer(False)", "No"),
    ]

    def __init__(self, question: str) -> None:
        super().__init__()
        self._question = question

    def compose(self) -> ComposeResult:
        """Question and key hint."""
        with Vertical(id=OVERLAY_ID):
            yield Label(self._question)
            yield Label("y / Enter yes · n / Esc no", classes=HINT_CLASS)

    def action_answer(self, answer: bool) -> None:
        """Return the answer."""
        self.dismiss(answer)


class MessageOverlay(ModalScreen[None]):
    """A titled list of lines (problems of *Check board*); Enter or Esc closes."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter,escape", "close", "Close"),
    ]

    def __init__(self, title: str, lines: Sequence[str]) -> None:
        super().__init__()
        self._title = title
        self._lines = tuple(lines)

    def compose(self) -> ComposeResult:
        """Title, scrollable lines and key hint."""
        with Vertical(id=OVERLAY_ID):
            yield Label(self._title)
            with VerticalScroll():
                yield Static("\n".join(self._lines), markup=False)
            yield Label("Enter / Esc close", classes=HINT_CLASS)

    def action_close(self) -> None:
        """Close the overlay."""
        self.dismiss(None)
