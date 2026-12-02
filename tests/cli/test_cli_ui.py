import argparse
import io
from pathlib import Path

import pytest

from helpers import RecordingOpener, RecordingReport
from mt_runner import Mt
from mytrello.cli.console import Console
from mytrello.cli.session import Session, SessionOptions
from mytrello.cli.ui_command import UiCommand
from mytrello.domain.actor import Actor
from mytrello.wiring import Ports


@pytest.mark.usefixtures("mt")
def test_mt_ui_starts_the_tui_on_the_located_board(root: Path) -> None:
    started: list[Path] = []
    console = Console(io.StringIO(), io.StringIO(), io.StringIO(), {}, root / "Backlog")
    ports = Ports(report=RecordingReport(), opener=RecordingOpener())
    session = Session(console, SessionOptions(None, Actor.HUMAN), ports)

    UiCommand(started.append).run(argparse.Namespace(), session)

    assert started == [root]


def test_help_lists_the_ui_command(mt: Mt) -> None:
    assert any(line.startswith("mt ui") for line in mt.ok("help"))
