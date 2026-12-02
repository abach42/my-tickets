from pathlib import Path

import pytest

from helpers import new_card
from mytrello.core.board import Board
from mytrello.tui.watcher import BoardWatcher


class Counter:
    def __init__(self) -> None:
        self.changes = 0

    def on_board_changed(self) -> None:
        self.changes += 1


def watched(root: Path) -> tuple[BoardWatcher, Counter]:
    watcher = BoardWatcher(root)
    counter = Counter()
    watcher.subscribe(counter)
    return watcher, counter


@pytest.mark.usefixtures("board")
def test_nothing_is_published_while_no_file_changes(root: Path) -> None:
    watcher, counter = watched(root)

    watcher.poll()

    assert counter.changes == 0


def test_a_new_card_file_is_published_once(board: Board, root: Path) -> None:
    watcher, counter = watched(root)
    new_card(board, "One")

    watcher.poll()
    watcher.poll()

    assert counter.changes == 1


@pytest.mark.usefixtures("board")
def test_files_of_the_tool_directory_are_ignored(root: Path) -> None:
    watcher, counter = watched(root)
    (root / ".mt").mkdir()
    (root / ".mt" / "heartbeat").write_text("x", encoding="utf-8")

    watcher.poll()

    assert counter.changes == 0
