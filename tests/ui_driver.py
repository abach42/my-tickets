"""The TUI driven by Textual's pilot on a test board, as the human would use it."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from textual.pilot import Pilot
from textual.screen import Screen
from textual.widgets import Static

from helpers import FixedClock, RecordingOpener, SequenceIds
from mytrello.core.board import Board
from mytrello.tui.app import MytrelloApp, ui_session
from mytrello.tui.board_screen import BoardCanvas, BoardScreen
from mytrello.tui.controller import CollectedProblems
from mytrello.wiring import Ports

WIDTH = 110
HEIGHT = 40
SETTLE_ROUNDS = 3


class Ui:
    """Presses keys and reads what the board view shows."""

    def __init__(self, app: MytrelloApp, pilot: Pilot[None], board: Board) -> None:
        self.app = app
        self.pilot = pilot
        self.board = board

    async def press(self, *keys: str) -> None:
        for key in keys:
            await self.pilot.press(key)
            await self.pilot.pause()
        # Workers may be waiting for an overlay, so they cannot be awaited;
        # a few event-loop rounds let the triggered action settle.
        for _ in range(SETTLE_ROUNDS):
            await self.pilot.pause()

    async def type(self, text: str) -> None:
        await self.press(*[_key_of(char) for char in text])

    @property
    def screen(self) -> Screen[object]:
        return self.app.screen

    def board_screen(self) -> BoardScreen:
        screen = self.app.screen
        assert isinstance(screen, BoardScreen)
        return screen

    def lines(self) -> list[str]:
        canvas = self.board_screen().query_one(BoardCanvas)
        return canvas.render().plain.splitlines()

    def status(self) -> str:
        return str(self.board_screen().query_one("#status", Static).render())

    def panel(self) -> str:
        return str(self.board_screen().query_one("#panel", Static).render())


def _key_of(char: str) -> str:
    names = {" ": "space", "_": "underscore", "-": "minus", "/": "slash"}
    return names.get(char, char)


@asynccontextmanager
async def running_ui(
    root: Path, size: tuple[int, int] = (WIDTH, HEIGHT)
) -> AsyncIterator[Ui]:
    report = CollectedProblems()
    ports = Ports(
        report=report, opener=RecordingOpener(), clock=FixedClock(), ids=SequenceIds()
    )
    session = ui_session(root, ports, report)
    app = MytrelloApp(session)
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        yield Ui(app, pilot, session.board)
