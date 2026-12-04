"""The `Prompts` port implemented with Textual overlays (Adapter)."""

from collections.abc import Sequence
from typing import override

from textual.app import App

from mytrello.tui.context import Choice, Prompts
from mytrello.tui.editor import CommentEditorOverlay, EditorOverlay
from mytrello.tui.overlays import ConfirmOverlay, InputOverlay, MessageOverlay
from mytrello.tui.picker import PickerOverlay

TELL_SECONDS = 4


class OverlayPrompts(Prompts):
    """Adapter: asks the human through modal overlays of the running app.

    Must be awaited inside a worker, as Textual's `push_screen_wait` requires.
    """

    def __init__(self, app: App[None]) -> None:
        self._app = app

    @override
    async def line(self, prompt: str, value: str) -> str | None:
        return await self._app.push_screen_wait(InputOverlay(prompt, value))

    @override
    async def text(self, prompt: str, value: str) -> str | None:
        return await self._app.push_screen_wait(EditorOverlay(prompt, value))

    @override
    async def comment(self, prompt: str, value: str) -> str | None:
        return await self._app.push_screen_wait(CommentEditorOverlay(prompt, value))

    @override
    async def pick[T](self, prompt: str, choices: Sequence[Choice[T]]) -> T | None:
        return await self._app.push_screen_wait(PickerOverlay(prompt, choices))

    @override
    async def confirm(self, question: str) -> bool:
        return await self._app.push_screen_wait(ConfirmOverlay(question))

    @override
    def tell(self, message: str) -> None:
        self._app.notify(message, timeout=TELL_SECONDS)

    @override
    def show(self, title: str, lines: Sequence[str]) -> None:
        self._app.push_screen(MessageOverlay(title, lines))
