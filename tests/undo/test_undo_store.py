from pathlib import Path

import pytest

from helpers import new_card, raw, run, run_as_ai, titles
from mytrello.core.board import Board
from mytrello.domain.errors import NotFoundError
from mytrello.undo.store import MAX_ENTRIES, UndoStore
from mytrello.wiring import Ports, undo_store


@pytest.fixture
def store(root: Path, ports: Ports) -> UndoStore:
    return undo_store(root, ports)


def test_human_writes_are_not_recorded(board: Board, store: UndoStore) -> None:
    new_card(board, "Fix login")

    assert store.entries() == []


def test_an_ai_write_is_recorded_with_command_card_and_summary(
    board: Board, store: UndoStore
) -> None:
    card = new_card(board, "Fix login")

    run_as_ai(board, "Card: Mark urgent", card=str(card.id))

    [entry] = store.entries()
    assert (entry.id, entry.command, entry.card) == ("U1", "Card: Mark urgent", "T001")
    assert entry.summary == "T001 urgent"


def test_undo_restores_the_previous_content(board: Board, store: UndoStore) -> None:
    card = new_card(board, "Fix login")
    before = raw(card.path)
    run_as_ai(board, "Card: Add note", card=str(card.id), text="Looked at it.")

    store.undo(store.entries()[-1])

    assert raw(card.path) == before
    assert store.entries() == []


def test_undo_moves_a_card_back(board: Board, store: UndoStore) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    store.undo(store.entries()[-1])

    assert titles(board, "Backlog") == ["Fix login"]
    assert titles(board, "In Progress") == []


def test_undo_renames_a_card_back(board: Board, store: UndoStore) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Rename", card=str(card.id), title="Fix logout")

    store.undo(store.entries()[-1])

    assert titles(board, "Backlog") == ["Fix login"]


def test_undo_deletes_a_card_the_ai_created(board: Board, store: UndoStore) -> None:
    run_as_ai(board, "Card: New", title="Release notes", lane="Backlog")

    store.undo(store.entries()[-1])

    assert titles(board, "Backlog") == []


def test_undo_renames_a_lane_back(board: Board, store: UndoStore) -> None:
    new_card(board, "Fix login")
    run_as_ai(board, "Lane: Rename", lane="Backlog", name="Inbox")

    store.undo(store.entries()[-1])

    assert [lane.name for lane in board.lanes()][:2] == ["Backlog", "In Progress"]
    assert titles(board, "Backlog") == ["Fix login"]


def test_undo_removes_a_lane_the_ai_created(board: Board, store: UndoStore) -> None:
    run_as_ai(board, "Lane: New", name="Review", text="")

    store.undo(store.entries()[-1])

    assert "Review" not in [lane.name for lane in board.lanes()]


def test_undoing_an_older_entry_first_undoes_newer_ones_on_the_same_card(
    board: Board, store: UndoStore
) -> None:
    card = new_card(board, "Fix login")
    other = new_card(board, "Write docs")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))
    run_as_ai(board, "Card: Mark urgent", card=str(other.id))
    run_as_ai(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")
    first = store.entries()[0]

    chain = store.chain(first)
    store.undo(first)

    assert [entry.id for entry in chain] == ["U3", "U1"]
    assert [entry.id for entry in store.entries()] == ["U2"]
    assert not board.card("Fix login").is_urgent
    assert board.card("Write docs").is_urgent


def test_a_file_changed_after_the_ai_write_is_reported(
    board: Board, store: UndoStore
) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))
    run(board, "Card: Add note", card=str(card.id), text="Mine.")

    changed = store.changed(store.entries()[-1])

    assert changed == ["Backlog/Fix_login.yaml"]


def test_an_unchanged_file_is_not_reported(board: Board, store: UndoStore) -> None:
    card = new_card(board, "Fix login")
    run_as_ai(board, "Card: Mark urgent", card=str(card.id))

    assert store.changed(store.entries()[-1]) == []


def test_only_the_last_fifty_entries_are_kept(board: Board, store: UndoStore) -> None:
    card = new_card(board, "Fix login")
    for number in range(MAX_ENTRIES + 2):
        run_as_ai(board, "Card: Add note", card=str(card.id), text=f"n{number}")

    entries = store.entries()

    assert len(entries) == MAX_ENTRIES
    assert entries[0].id == "U3"
    assert not (board.root / ".mt" / "undo" / "U1").exists()


def test_an_unknown_entry_is_not_found(store: UndoStore) -> None:
    with pytest.raises(NotFoundError, match="undo entry U9 not found"):
        store.entry("U9")
