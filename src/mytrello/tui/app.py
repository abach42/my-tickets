"""The Textual app and the composition root of `mt ui` (09 §9.2 D)."""

from dataclasses import dataclass
from pathlib import Path

from textual.app import App

from mytrello.core.board import Board
from mytrello.tui.board_actions import board_actions
from mytrello.tui.board_screen import BoardScreen, BoardViewParts
from mytrello.tui.card_actions import card_actions
from mytrello.tui.card_screen import CardScreens, CardViewParts
from mytrello.tui.collectors import board_collectors, card_collectors
from mytrello.tui.controller import BoardController, CollectedProblems
from mytrello.tui.prompts import OverlayPrompts
from mytrello.tui.watcher import BoardWatcher
from mytrello.wiring import Ports, open_board

POLL_SECONDS = 1.0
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
    """What the TUI works on: the board, its `check` output and its files."""

    board: Board
    report: CollectedProblems
    watcher: BoardWatcher


class MytrelloApp(App[None]):
    """The TUI: starts with the board view of one board (D-26); always human."""

    CSS = CSS
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, session: UiSession) -> None:
        super().__init__()
        self._session = session

    def on_mount(self) -> None:
        """Open the board view."""
        prompts = OverlayPrompts(self)
        session = self._session
        registry = session.board.registry
        controller = BoardController(session.board, session.report, prompts)
        card_parts = CardViewParts(
            card_actions(registry, card_collectors()), prompts, session.watcher
        )
        parts = BoardViewParts(prompts, CardScreens(controller, card_parts))
        actions = board_actions(registry, board_collectors())
        screen = BoardScreen(controller, actions, parts)
        self.push_screen(screen)
        session.watcher.subscribe(screen)
        self.set_interval(POLL_SECONDS, session.watcher.poll)


def ui_session(root: Path, ports: Ports, report: CollectedProblems) -> UiSession:
    """The session of a board; `ports.report` must be `report`."""
    return UiSession(open_board(root, ports), report, BoardWatcher(root))


def run_ui(root: Path) -> None:
    """`mt ui`: run the TUI on the board at `root` until the human quits."""
    report = CollectedProblems()
    MytrelloApp(ui_session(root, Ports(report=report), report)).run()
