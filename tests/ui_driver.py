"""The TUI driven by Textual's pilot on a test board, as the human would use it."""

import html
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from textual.pilot import Pilot
from textual.screen import Screen
from textual.widgets import Static

from helpers import (
    FixedClock,
    FixedStopwatch,
    FixedTicker,
    RecordingLauncher,
    RecordingOpener,
    SequenceIds,
)
from mytrello.core.board import Board
from mytrello.tui.app import MytrelloApp, UiSession, ui_session
from mytrello.tui.board_screen import BoardCanvas, BoardScreen
from mytrello.tui.card_screen import CardScreen, PageCanvas
from mytrello.tui.controller import CollectedProblems
from mytrello.wiring import Ports

WIDTH = 110
HEIGHT = 40
SETTLE_ROUNDS = 3


class Ui:
    """Presses keys and reads what the board view shows."""

    def __init__(
        self, app: MytrelloApp, pilot: Pilot[None], session: UiSession
    ) -> None:
        self.app = app
        self.pilot = pilot
        self.session = session
        self.board: Board = session.board
        self.opener = RecordingOpener()
        self.stopwatch = FixedStopwatch()
        self.launcher = RecordingLauncher()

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

    def card_screen(self) -> CardScreen:
        screen = self.app.screen
        assert isinstance(screen, CardScreen)
        return screen

    def page(self) -> list[str]:
        canvas = self.card_screen().query_one(PageCanvas)
        return canvas.render().plain.splitlines()

    def drawn(self) -> str:
        """What the terminal shows, from the screenshot (not the widgets' render)."""
        svg = self.app.export_screenshot()
        return html.unescape(re.sub(r"<[^>]+>", "", svg)).replace(" ", " ")

    def card_panel(self) -> str:
        return str(self.card_screen().query_one("#panel", Static).render())


def activity(view: Ui | Screen[object]) -> str:
    screen = view
    if isinstance(view, Ui):
        screen = view.screen
    line = screen.query_one("#activity", Static)
    if not line.display:
        return ""
    return str(line.render()).strip()


def _key_of(char: str) -> str:
    names = {" ": "space", "_": "underscore", "-": "minus", "/": "slash"}
    return names.get(char, char)


@dataclass(frozen=True)
class _Doubles:
    opener: RecordingOpener
    stopwatch: FixedStopwatch
    launcher: RecordingLauncher


def _test_session(root: Path) -> tuple[UiSession, _Doubles]:
    report = CollectedProblems()
    launcher = RecordingLauncher()
    opener = RecordingOpener()
    ports = Ports(
        report=report,
        opener=opener,
        clock=FixedClock(),
        ids=SequenceIds(),
        ticker=FixedTicker(),
        launcher=launcher,
    )
    stopwatch = FixedStopwatch()
    session = replace(ui_session(root, ports, report), stopwatch=stopwatch)
    return session, _Doubles(opener, stopwatch, launcher)


@asynccontextmanager
async def running_ui(
    root: Path, size: tuple[int, int] = (WIDTH, HEIGHT)
) -> AsyncIterator[Ui]:
    session, doubles = _test_session(root)
    session.bridge.open(4711)
    app = MytrelloApp(session)
    try:
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            ui = Ui(app, pilot, session)
            ui.opener = doubles.opener
            ui.stopwatch = doubles.stopwatch
            ui.launcher = doubles.launcher
            yield ui
    finally:
        session.bridge.close()
