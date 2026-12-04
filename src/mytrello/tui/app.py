"""The Textual app and the composition root of `mt ui` (09 §9.2 D)."""

import os
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import override

from textual.app import App

from mytrello.core.board import Board
from mytrello.core.hooks import TimerHooks
from mytrello.session.bridge import SessionBridge
from mytrello.session.heartbeat import HEARTBEAT_SECONDS
from mytrello.tui.action_player import ActionPlayer, CommandRunner, Playback, Stage
from mytrello.tui.board_actions import board_actions
from mytrello.tui.board_screen import BoardScreen, BoardViewParts
from mytrello.tui.card_actions import card_actions
from mytrello.tui.card_screen import CardScreens, CardViewParts
from mytrello.tui.collectors import board_collectors, card_collectors
from mytrello.tui.controller import BoardController, BoardModel, CollectedProblems
from mytrello.tui.copilot import CopilotParts, TuiCopilot
from mytrello.tui.presence import AiPresence, MonotonicStopwatch, Stopwatch
from mytrello.tui.prompts import OverlayPrompts
from mytrello.tui.proposal_desk import ProposalDesk
from mytrello.tui.screen_text import ScreenPublisher
from mytrello.tui.watcher import BoardWatcher
from mytrello.undo.store import UndoStore
from mytrello.wiring import (
    Ports,
    open_board,
    session_bridge,
    timer_hooks,
    trash_store,
    undo_store,
)

POLL_SECONDS = 1.0
SCREEN_SECONDS = 0.2
PLAYER_SECONDS = 0.1
SECONDS_PER_MINUTE = 60
CSS = """
BoardCanvas { height: 1fr; }
PageCanvas { height: 1fr; }
#status { height: 1; background: $boost; }
#panel { height: auto; }
#activity { height: auto; }
#overlay {
    width: 80%; max-width: 100; height: auto; max-height: 80%;
    border: round $accent; background: $surface; padding: 0 1;
}
#overlay OptionList { height: auto; max-height: 20; }
#overlay VerticalScroll { height: auto; max-height: 30; }
#editor { width: 100%; height: 100%; background: $surface; }
#editor TextArea { height: 1fr; }
CommentEditorOverlay { align: center bottom; background: $background 0%; }
#comment-editor {
    width: 100%; height: 10; background: $surface; border-top: solid $accent;
}
#comment-editor TextArea { height: 1fr; }
.hint { color: $text-muted; }
InputOverlay, ConfirmOverlay, MessageOverlay, PickerOverlay { align: center middle; }
"""


@dataclass(frozen=True)
class UiSession:
    """What the TUI works on: the board, its `check` output, files, AI session, undo.

    `stopwatch` times the AI cursor and the action delay; tests replace it.
    """

    board: Board
    report: CollectedProblems
    watcher: BoardWatcher
    bridge: SessionBridge
    undo: UndoStore
    trash: UndoStore
    timers: TimerHooks
    stopwatch: Stopwatch = field(default_factory=MonotonicStopwatch)


class AppStage(Stage):
    """Where the AI's actions show: the view the human looks at."""

    def __init__(
        self, app: App[None], publisher: ScreenPublisher, presence: AiPresence
    ) -> None:
        self._app = app
        self._publisher = publisher
        self._presence = presence

    @override
    def is_busy(self) -> bool:
        view: object = self._publisher.view
        shown: object = self._app.screen
        return view is None or shown is not view

    @override
    def point_at(self, card: str) -> None:
        self._presence.point_at(card)
        self._redraw()

    @override
    def show(self, line: str) -> None:
        self._presence.say(line)
        self._redraw()

    def _redraw(self) -> None:
        view = self._publisher.view
        if view is None:
            return
        view.reload()


class MytrelloApp(App[None]):
    """The TUI: starts with the board view of one board (D-26); always human."""

    CSS = CSS
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, session: UiSession) -> None:
        super().__init__()
        self._session = session
        self._publisher = ScreenPublisher(session.bridge)
        self._prompts = OverlayPrompts(self)
        presence = AiPresence(session.stopwatch)
        stage = AppStage(self, self._publisher, presence)
        playback = Playback(session.bridge.queue, CommandRunner(session.board), stage)
        self.player = ActionPlayer(playback, session.stopwatch)
        parts = CopilotParts(session.bridge, self.player, presence)
        self.copilot = TuiCopilot(parts, self._prompts)

    def on_mount(self) -> None:
        """Open the board view; poll files, beat the heart, publish, play actions."""
        session = self._session
        session.watcher.subscribe(self.player)
        session.watcher.subscribe(self.copilot)
        session.board.subscribe(self.copilot)
        screen = self._board_screen()
        self.push_screen(screen)
        session.watcher.subscribe(screen)
        self.set_interval(POLL_SECONDS, session.watcher.poll)
        self.set_interval(HEARTBEAT_SECONDS, session.bridge.beat)
        self.set_interval(SCREEN_SECONDS, self._publisher.publish)
        self.set_interval(PLAYER_SECONDS, self.player.tick)
        self._start_timer_hooks()

    def _start_timer_hooks(self) -> None:
        """Periodic hooks of `.board.yaml` run now and then every few minutes."""
        timers = self._session.timers
        for hook in timers.timers():
            timers.fire(hook)
            self.set_interval(
                hook.minutes * SECONDS_PER_MINUTE, partial(timers.fire, hook)
            )

    def _board_screen(self) -> BoardScreen:
        session = self._session
        registry = session.board.registry
        desk = ProposalDesk(session.board, session.bridge)
        presence = self.copilot.presence
        model = BoardModel(session.board, session.report, desk, session.undo, presence)
        controller = BoardController(model, self._prompts)
        card_parts = CardViewParts(
            card_actions(registry, card_collectors()),
            self._prompts,
            session.watcher,
            self._publisher,
            self.copilot,
            session.undo,
        )
        card_views = CardScreens(controller, card_parts)
        parts = BoardViewParts(
            self._prompts, card_views, self._publisher, self.copilot, session.undo
        )
        actions = board_actions(registry, board_collectors(), session.trash)
        return BoardScreen(controller, actions, parts)


def ui_session(root: Path, ports: Ports, report: CollectedProblems) -> UiSession:
    """The session of a board; `ports.report` must be `report`.

    The co-pilot session is not opened yet (see `run_ui`).
    """
    bridge = session_bridge(root, ports)
    undo = undo_store(root, ports)
    watcher = BoardWatcher(root, (*bridge.watched_files, undo.watched_file))
    board = open_board(root, ports)
    trash = trash_store(root, ports)
    timers = timer_hooks(root, ports)
    return UiSession(board, report, watcher, bridge, undo, trash, timers)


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
