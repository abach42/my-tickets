"""Fuzzy-searchable list overlay for lanes, labels, cards and commands (05 §5.2)."""

from collections.abc import Sequence
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Label, OptionList
from textual.widgets.option_list import Option

from mytrello.tui.context import Choice
from mytrello.tui.fuzzy import fuzzy_filter
from mytrello.tui.overlays import HINT_CLASS, OVERLAY_ID


class PickerOverlay[T](ModalScreen[T | None]):
    """Type to filter, ↑↓ to choose, Enter to pick, Esc to cancel."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel"),
        Binding("up", "cursor(-1)", "Up", show=False),
        Binding("down", "cursor(1)", "Down", show=False),
    ]

    def __init__(self, prompt: str, choices: Sequence[Choice[T]]) -> None:
        super().__init__()
        self._prompt = prompt
        self._choices = tuple(choices)
        self._shown: list[Choice[T]] = list(self._choices)

    def compose(self) -> ComposeResult:
        """Prompt, filter input, list and key hint."""
        with Vertical(id=OVERLAY_ID):
            yield Label(self._prompt)
            yield Input(placeholder="type to filter")
            yield OptionList(*self._options())
            yield Label("↑↓ choose · Enter pick · Esc cancel", classes=HINT_CLASS)

    def on_mount(self) -> None:
        """Start with the first entry highlighted and the filter focused."""
        self.query_one(Input).focus()
        self._highlight_first()

    def on_input_changed(self, event: Input.Changed) -> None:
        """Filter the list by the typed text."""
        self._shown = fuzzy_filter(event.value, self._choices, _search_text)
        options = self.query_one(OptionList)
        options.clear_options()
        options.add_options(self._options())
        self._highlight_first()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter: pick the highlighted entry."""
        event.stop()
        highlighted = self.query_one(OptionList).highlighted
        if highlighted is None:
            return
        self.dismiss(self._shown[highlighted].value)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Click or Enter in the list: pick that entry."""
        event.stop()
        self.dismiss(self._shown[event.option_index].value)

    def action_cursor(self, step: int) -> None:
        """Move the highlight."""
        options = self.query_one(OptionList)
        current = options.highlighted or 0
        options.highlighted = max(0, min(current + step, len(self._shown) - 1))

    def action_cancel(self) -> None:
        """Esc: pick nothing."""
        self.dismiss(None)

    def _options(self) -> list[Option]:
        return [Option(choice.label) for choice in self._shown]

    def _highlight_first(self) -> None:
        if not self._shown:
            return
        self.query_one(OptionList).highlighted = 0


def _search_text[T](choice: Choice[T]) -> str:
    return f"{choice.label} {choice.search}"
