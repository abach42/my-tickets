"""Fixtures: a fresh board in a temporary directory with controlled clock and ids."""

from pathlib import Path

import pytest

from helpers import (
    FixedClock,
    RecordingLauncher,
    RecordingOpener,
    RecordingReport,
    SequenceIds,
)
from mytrello.core.board import Board
from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.wiring import Ports, board_at, open_board


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture
def report() -> RecordingReport:
    return RecordingReport()


@pytest.fixture
def opener() -> RecordingOpener:
    return RecordingOpener()


@pytest.fixture
def ports(clock: FixedClock, report: RecordingReport, opener: RecordingOpener) -> Ports:
    launcher = RecordingLauncher()
    return Ports(
        report=report, opener=opener, clock=clock, ids=SequenceIds(), launcher=launcher
    )


@pytest.fixture
def launcher(ports: Ports) -> RecordingLauncher:
    assert isinstance(ports.launcher, RecordingLauncher)
    return ports.launcher


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path / "board"


@pytest.fixture
def board(root: Path, ports: Ports) -> Board:
    lanes = ("Backlog", "In Progress")
    board_at(root, ports).run("Board: Init", Arguments({"lanes": lanes}), Actor.HUMAN)
    return open_board(root, ports)
