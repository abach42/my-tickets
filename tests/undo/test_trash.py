from pathlib import Path

import pytest

from helpers import new_card, raw, run, run_as_ai, titles
from mytrello.core.board import Board
from mytrello.undo.store import UndoStore
from mytrello.wiring import Ports, trash_store, undo_store


@pytest.fixture
def trash(root: Path, ports: Ports) -> UndoStore:
    return trash_store(root, ports)


def test_a_card_the_human_deletes_goes_to_the_trash(
    board: Board, trash: UndoStore
) -> None:
    card = new_card(board, "Fix login")

    run(board, "Card: Delete", card=str(card.id))

    [entry] = trash.entries()
    assert (entry.command, entry.card) == ("Card: Delete", "T001")


def test_other_human_writes_do_not_go_to_the_trash(
    board: Board, trash: UndoStore
) -> None:
    card = new_card(board, "Fix login")

    run(board, "Card: Mark urgent", card=str(card.id))

    assert trash.entries() == []


def test_ai_writes_do_not_go_to_the_trash(board: Board, trash: UndoStore) -> None:
    card = new_card(board, "Fix login")

    run_as_ai(board, "Card: Mark urgent", card=str(card.id))

    assert trash.entries() == []


def test_a_human_deletion_is_not_an_ai_undo_entry(
    board: Board, root: Path, ports: Ports
) -> None:
    card = new_card(board, "Fix login")

    run(board, "Card: Delete", card=str(card.id))

    assert undo_store(root, ports).entries() == []


def test_restoring_brings_the_card_back_unchanged(
    board: Board, trash: UndoStore
) -> None:
    card = new_card(board, "Fix login")
    run(board, "Card: Add note", card=str(card.id), text="Keep me.")
    before = raw(card.path)
    run(board, "Card: Delete", card=str(card.id))

    trash.undo(trash.entries()[-1])

    assert titles(board, "Backlog") == ["Fix login"]
    assert raw(card.path) == before
    assert trash.entries() == []


def test_a_new_card_with_the_same_title_blocks_the_restore(
    board: Board, trash: UndoStore
) -> None:
    card = new_card(board, "Fix login")
    run(board, "Card: Delete", card=str(card.id))
    new_card(board, "Fix login")

    assert trash.changed(trash.entries()[-1]) == ["Backlog/Fix_login.yaml"]
