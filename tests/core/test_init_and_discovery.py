import shutil
from pathlib import Path

import pytest

from helpers import raw, run
from mytrello.core.board import Board
from mytrello.core.discovery import locate_board
from mytrello.domain.errors import BoardNotFoundError
from mytrello.wiring import Ports, open_board


def lane_directories(root: Path) -> list[str]:
    return sorted(path.name for path in root.iterdir() if path.is_dir())


@pytest.mark.usefixtures("board")
def test_init_creates_board_file_lanes_and_fixed_lanes(root: Path) -> None:
    assert (root / ".board.yaml").is_file()
    assert lane_directories(root) == ["Backlog", "Done", "In_Progress", "Pending"]


@pytest.mark.usefixtures("board")
def test_init_writes_the_lane_order(root: Path) -> None:
    assert raw(root / ".board.yaml") == "lanes: [Backlog, In Progress]\n"


@pytest.mark.usefixtures("board")
def test_init_writes_default_meanings_of_fixed_lanes(root: Path) -> None:
    meaning = raw(root / "Done" / ".lane.yaml")

    expected = (
        "meaning: |\n  Finished. Do not work on these cards any more unless asked to.\n"
    )
    assert meaning == expected


def test_lanes_are_shown_in_order_with_fixed_lanes_last(board: Board) -> None:
    names = [lane.name for lane in board.lanes()]

    assert names == ["Backlog", "In Progress", "Pending", "Done"]


def test_init_never_overwrites_existing_files(board: Board, root: Path) -> None:
    (root / "Done" / ".lane.yaml").write_text("meaning: mine\n", encoding="utf-8")

    run(board, "Board: Init", lanes=("Backlog",))

    assert raw(root / "Done" / ".lane.yaml") == "meaning: mine\n"


def test_init_on_existing_board_only_adds_missing_lanes(
    board: Board, root: Path
) -> None:
    run(board, "Board: Init", lanes=("Backlog", "Review"))

    assert raw(root / ".board.yaml") == "lanes: [Backlog, In Progress, Review]\n"
    assert (root / "Review").is_dir()


@pytest.mark.usefixtures("board")
def test_missing_fixed_lane_is_recreated_on_open(root: Path, ports: Ports) -> None:
    shutil.rmtree(root / "Pending")

    open_board(root, ports)

    assert (root / "Pending" / ".lane.yaml").is_file()


@pytest.mark.usefixtures("board")
def test_board_option_wins(root: Path, tmp_path: Path) -> None:
    found = locate_board(str(root), {"MT_BOARD": str(tmp_path)}, tmp_path)

    assert found == root


@pytest.mark.usefixtures("board")
def test_environment_variable_comes_second(root: Path, tmp_path: Path) -> None:
    assert locate_board(None, {"MT_BOARD": str(root)}, tmp_path) == root


@pytest.mark.usefixtures("board")
def test_board_is_found_in_a_parent_directory(root: Path) -> None:
    assert locate_board(None, {}, root / "Backlog") == root


def test_directory_without_board_file_is_not_a_board(tmp_path: Path) -> None:
    with pytest.raises(BoardNotFoundError):
        locate_board(str(tmp_path), {}, tmp_path)
