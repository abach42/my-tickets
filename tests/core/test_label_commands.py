from pathlib import Path

import pytest

from helpers import new_card, raw, run
from mytrello.core.board import Board
from mytrello.domain.errors import AlreadyExistsError, NotFoundError
from mytrello.domain.settings import LabelColor


@pytest.fixture
def labelled(board: Board) -> Board:
    run(board, "Board: Define label", label="bug", color="red")
    run(board, "Board: Define label", label="review", color="yellow")
    new_card(board, "Task")
    run(board, "Card: Add label", card="Task", labels=("bug", "review"))
    return board


def test_labels_are_defined_with_colors(labelled: Board, root: Path) -> None:
    assert labelled.settings().labels == {"bug": LabelColor.RED, "review": "yellow"}
    assert "labels:\n  bug: red\n  review: yellow\n" in raw(root / ".board.yaml")


def test_card_gets_several_labels(labelled: Board) -> None:
    assert labelled.card("Task").labels == ("bug", "review")


def test_undefined_label_cannot_be_added(labelled: Board) -> None:
    with pytest.raises(NotFoundError, match="not defined"):
        run(labelled, "Card: Add label", card="Task", labels=("idea",))


def test_label_is_removed_from_the_card(labelled: Board) -> None:
    run(labelled, "Card: Remove label", card="Task", labels=("bug",))

    assert labelled.card("Task").labels == ("review",)


def test_removing_the_last_label_removes_the_field(labelled: Board) -> None:
    run(labelled, "Card: Remove label", card="Task", labels="bug,review")

    assert "labels" not in raw(labelled.card("Task").path)


def test_label_cannot_be_defined_twice(labelled: Board) -> None:
    with pytest.raises(AlreadyExistsError):
        run(labelled, "Board: Define label", label="bug", color="blue")


def test_rename_renames_the_label_on_all_cards(labelled: Board) -> None:
    run(labelled, "Board: Rename label", label="bug", name="defect")

    assert labelled.card("Task").labels == ("defect", "review")
    assert list(labelled.settings().labels) == ["defect", "review"]


def test_delete_removes_the_label_from_all_cards(labelled: Board) -> None:
    run(labelled, "Board: Delete label", label="bug")

    assert labelled.card("Task").labels == ("review",)
    assert not labelled.settings().defines("bug")


def test_recolor_changes_only_the_color(labelled: Board) -> None:
    run(labelled, "Board: Recolor label", label="bug", color="purple")

    assert labelled.settings().color_of("bug") is LabelColor.PURPLE


def test_unknown_color_is_rejected(labelled: Board) -> None:
    with pytest.raises(Exception, match="unknown color"):
        run(labelled, "Board: Recolor label", label="bug", color="pink")


def test_label_on_card_but_not_on_board_is_kept_and_gray(labelled: Board) -> None:
    path = labelled.card("Task").path
    path.write_text(raw(path).replace("review]", "review, legacy]"), "utf-8")

    run(labelled, "Card: Add label", card="Task", labels=("bug",))

    assert labelled.card("Task").labels == ("bug", "review", "legacy")
    assert labelled.settings().color_of("legacy") is LabelColor.GRAY
