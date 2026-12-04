"""Starting the board's hooks: on card moves and periodically (D-57)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, override

from mytrello.core.events import WriteEvent, WriteListener
from mytrello.core.repository import BoardRepository
from mytrello.domain.hooks import CardMove, TimerHook

LOG_FILE = "hooks.log"
BOARD_VARIABLE = "MT_BOARD"


@dataclass(frozen=True)
class Launch:
    """A command to start in the background, its environment and its log file."""

    command: str
    environment: Mapping[str, str]
    log: Path


class Launcher(Protocol):
    """Output port: starts a command without waiting for it."""

    def launch(self, launch: Launch) -> None:
        """Start the command; its output goes to the log."""
        ...


def move_environment(root: Path, move: CardMove) -> dict[str, str]:
    """What a move hook learns about the move, as environment variables."""
    return {
        BOARD_VARIABLE: str(root),
        "MT_CARD_ID": move.card,
        "MT_CARD_TITLE": move.title,
        "MT_FROM": move.source,
        "MT_TO": move.target,
    }


class MoveHooks(WriteListener):
    """Observer: a write that moved a card starts the matching move hooks."""

    def __init__(self, board: BoardRepository, launcher: Launcher) -> None:
        self._board = board
        self._launcher = launcher

    @override
    def on_write(self, event: WriteEvent) -> None:
        move = event.move
        if move is None:
            return
        root = self._board.layout.root
        log = self._board.layout.tool_directory / LOG_FILE
        for hook in self._board.settings().hooks.for_move(move):
            self._launcher.launch(Launch(hook.run, move_environment(root, move), log))


class TimerHooks:
    """Starts the periodic hooks of a board (the TUI calls it on its timers)."""

    def __init__(self, board: BoardRepository, launcher: Launcher) -> None:
        self._board = board
        self._launcher = launcher

    def timers(self) -> tuple[TimerHook, ...]:
        """The periodic hooks of the board."""
        return self._board.settings().hooks.timers

    def fire(self, hook: TimerHook) -> None:
        """Start one periodic hook now."""
        layout = self._board.layout
        environment = {BOARD_VARIABLE: str(layout.root)}
        self._launcher.launch(
            Launch(hook.run, environment, layout.tool_directory / LOG_FILE)
        )
