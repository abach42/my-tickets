"""Fixture: a temporary board with two labels, driven through `mt`."""

from pathlib import Path

import pytest

from helpers import FixedClock
from mt_runner import Mt


@pytest.fixture
def mt(root: Path, clock: FixedClock) -> Mt:
    runner = Mt(root.parent, clock)
    runner.ok("init", "board", "--lanes", "Backlog,In Progress")
    runner.cwd = root
    labels = "labels:\n  bug: red\n  review: yellow\n"
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write(labels)
    return runner
