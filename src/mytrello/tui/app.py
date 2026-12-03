"""The Textual app and the composition root of `mt ui` (09 §9.2 D)."""

import os
from dataclasses import dataclass
from pathlib import Path

from textual.app import App

from mytrello.core.board import Board
from mytrello.session.bridge import SessionBridge
from mytrello.session.heartbeat import HEARTBEAT_SECONDS
from mytrello.tui.board_actions import board_actions
from mytrello.tui.board_screen import BoardScreen, BoardViewParts
from mytrello.tui.card_actions import card_actions
from mytrello.tui.card_screen import CardScreens, CardViewParts
from mytrello.tui.collectors import board_collectors, card_collectors
from mytrello.tui.controller import BoardController, BoardModel, CollectedProblems
from mytrello.tui.prompts import OverlayPrompts
from mytrello.tui.proposal_desk import ProposalDesk
from mytrello.tui.screen_text import ScreenPublisher
from mytrello.tui.watcher import BoardWatcher
from mytrello.wiring import Ports, open_board, session_bridge

POLL_SECONDS = 1.0
SCREEN_SECONDS = 0.2
CSS = """
BoardCanvas { height: 1fr; }
PageCanvas { height: 1fr; }
#status { height: 1; background: $boost; }
#panel { height: auto; }
#overlay {
    width: 80%; max-width: 100; height: auto; max-height: 80%;
    border: round $accent; background: $surface; padding: 0 1;
}
#overlay OptionList { height: auto; max-height: 20; }
#overlay VerticalScroll { height: auto; max-height: 30; }
#editor { width: 100%; height: 100%; background: $surface; }
#editor TextArea { height: 1fr; }
.hint { color: $text-muted; }
InputOverlay, ConfirmOverlay, MessageOverlay, PickerOverlay { align: center middle; }
"""


@dataclass(frozen=True)
class UiSession:
    """What the TUI works on: the board, its `check` output, files and AI session."""

    board: Board
    report: CollectedProblems
    watcher: BoardWatcher
    bridge: SessionBridge


class MytrelloApp(App[None]):
    """The TUI: starts with the board view of one board (D-26); always human."""

    CSS = CSS
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, session: UiSession) -> None:
        super().__init__()
        self._session = session

    def on_mount(self) -> None:
        """Open the board view; poll files, beat the heart, publish the screen."""
        session = self._session
        publisher = ScreenPublisher(session.bridge)
        screen = self._board_screen(publisher)
        self.push_screen(screen)
        session.watcher.subscribe(screen)
        self.set_interval(POLL_SECONDS, session.watcher.poll)
        self.set_interval(HEARTBEAT_SECONDS, session.bridge.beat)
        self.set_interval(SCREEN_SECONDS, publisher.publish)

    def _board_screen(self, publisher: ScreenPublisher) -> BoardScreen:
        prompts = OverlayPrompts(self)
        session = self._session
        registry = session.board.registry
        desk = ProposalDesk(session.board, session.bridge)
        model = BoardModel(session.board, session.report, desk)
        controller = BoardController(model, prompts)
        card_actions_ = card_actions(registry, card_collectors())
        card_parts = CardViewParts(card_actions_, prompts, session.watcher, publisher)
        parts = BoardViewParts(prompts, CardScreens(controller, card_parts), publisher)
        actions = board_actions(registry, board_collectors())
        return BoardScreen(controller, actions, parts)


def ui_session(root: Path, ports: Ports, report: CollectedProblems) -> UiSession:
    """The session of a board; `ports.report` must be `report`.

    The co-pilot session is not opened yet (see `run_ui`).
    """
    bridge = session_bridge(root, ports)
    watcher = BoardWatcher(root, (bridge.watched_file,))
    return UiSession(open_board(root, ports), report, watcher, bridge)


def run_ui(root: Path) -> None:
    """`mt ui`: run the TUI on the board at `root` until the human quits.

    Opens the co-pilot session first (a second TUI on the board refuses to
    start) and removes it on exit.
    """
    report = CollectedProblems()
    session = ui_session(root, Ports(report=report), report)
    session.bridge.open(os.getpid())
    try:
        MytrelloApp(session).run()
    finally:
        session.bridge.close()
