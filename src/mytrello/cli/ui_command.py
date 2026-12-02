"""`mt ui`: start the TUI on the board (05)."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import override

from mytrello.cli.arguments import CliArgument
from mytrello.cli.command import CliCommand
from mytrello.cli.session import Session

type Launcher = Callable[[Path], None]


class UiCommand(CliCommand):
    """Command: runs the TUI on the located board until the human quits."""

    def __init__(self, launcher: Launcher) -> None:
        self._launcher = launcher

    @property
    @override
    def name(self) -> str:
        return "ui"

    @property
    @override
    def summary(self) -> str:
        return "Open the board in the TUI (human surface)."

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        return ()

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        self._launcher(session.root())


def launch_ui(root: Path) -> None:
    """Run the TUI on the board at `root`."""
    # Imported on use: every other `mt` call (the AI's) stays free of Textual's
    # start-up cost.
    from mytrello.tui.app import run_ui  # noqa: PLC0415

    run_ui(root)
