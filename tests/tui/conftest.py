"""Fixture: the shared test board with the labels `bug` (red) and `review` (yellow)."""

import pytest

from helpers import run
from mytrello.core.board import Board


@pytest.fixture
def labelled(board: Board) -> Board:
    run(board, "Board: Define label", label="bug", color="red")
    run(board, "Board: Define label", label="review", color="yellow")
    return board
