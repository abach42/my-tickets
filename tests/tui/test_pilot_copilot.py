from pathlib import Path

import pytest

from helpers import START, new_card, titles
from mytrello.core.board import Board
from mytrello.core.registry import ArgumentValue
from mytrello.session.proposal import ProposalState, ProposedCommand
from ui_driver import Ui, running_ui

PUBLISH_DELAY = 0.5


async def propose(
    ui: Ui, name: str, reason: str = "r", **values: ArgumentValue
) -> None:
    ui.session.bridge.propose([ProposedCommand(name, values)], reason, START)
    ui.session.watcher.poll()
    await ui.press()


def states(ui: Ui) -> list[str]:
    return [str(proposal.state) for proposal in ui.session.bridge.proposals()]


def screen_file(root: Path) -> str:
    return (root / ".mt" / "session" / "screen.txt").read_text(encoding="utf-8")


async def test_a_move_proposal_shows_as_ghost_marker(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Move to lane…", "Deployed.", card="T001", lane="Done")
        lines = ui.lines()

    assert any("→ Done?" in line for line in lines)


async def test_the_status_line_counts_proposals_and_shows_the_reason(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Mark urgent", "Customer waits.", card="T001")
        status = ui.status()

    assert status.endswith("AI: 1 proposal · AI: Customer waits.")


async def test_label_and_urgent_ghosts_are_drawn(labelled: Board, root: Path) -> None:
    new_card(labelled, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Add label", card="T001", labels=("bug",))
        await propose(ui, "Card: Mark urgent", card="T001")
        ui.stopwatch.advance(31)
        lines = ui.lines()

    assert any("▶!?Fix login" in line for line in lines)
    assert any("+bug?" in line for line in lines)


@pytest.mark.usefixtures("board")
async def test_a_proposed_new_card_shows_in_its_lane(root: Path) -> None:
    async with running_ui(root) as ui:
        await propose(ui, "Card: New", title="Release notes", lane="Backlog")
        lines = ui.lines()

    assert any("+?Release notes" in line for line in lines)


async def test_tab_accepts_the_proposal_on_the_selected_card(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Move to lane…", card="T001", lane="In Progress")
        await ui.press("tab")
        found = states(ui)

    assert titles(board, "In Progress") == ["Fix login"]
    assert found == ["accepted"]


async def test_an_accepted_comment_is_written_by_the_ai(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Add note", card="T001", text="Cause found.")
        await ui.press("tab")

    assert board.card("T001").worklog.entries[0].by == "ai"


async def test_delete_rejects_the_proposal(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Mark urgent", card="T001")
        await ui.press("delete")
        found, lines = states(ui), ui.lines()

    assert found == ["rejected"]
    assert not board.card("T001").is_urgent
    assert not any("!?" in line for line in lines)


async def test_the_panel_offers_proposal_keys_only_while_there_are_some(
    labelled: Board, root: Path
) -> None:
    new_card(labelled, "Fix login")
    async with running_ui(root) as ui:
        before = ui.panel()
        await propose(ui, "Card: Mark urgent", card="T001")
        await propose(ui, "Card: Add label", card="T001", labels=("bug",))
        after = ui.panel()

    assert "Accept AI proposal" not in before
    assert "Accept AI proposal 1/2" in after
    assert "Reject AI proposal 1/2" in after


async def test_full_stop_selects_the_next_card_with_a_proposal(
    board: Board, root: Path
) -> None:
    new_card(board, "First")
    new_card(board, "Second")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Mark urgent", card="T002")
        await ui.press("full_stop")
        selected = ui.board_screen().state.selection("Backlog").key

    assert selected == "T002"


async def test_a_proposal_that_can_no_longer_run_expires(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Move to lane…", card="T001", lane="Done")
        await ui.press("d")
        found, status = states(ui), ui.status()

    assert found == [str(ProposalState.EXPIRED)]
    assert "AI:" not in status


async def test_a_failing_proposal_is_marked_failed(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Rename", card="T001", title="New title")
        new_card(board, "New title")
        await ui.press("tab")
        found = states(ui)

    assert found == ["failed"]


async def test_the_card_view_shows_a_proposed_comment_as_ghost_block(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await propose(ui, "Card: Add note", "Explains it.", card="T001", text="Draft")
        await ui.press("enter")
        page = [line.rstrip() for line in ui.page()]

    assert any(line.startswith("╔ AI proposal") for line in page)
    assert "║ Draft" in [line[:7] for line in page]
    assert any("Reason: Explains it." in line for line in page)


async def test_tab_accepts_in_the_card_view(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.press("enter")
        await propose(ui, "Card: Add note", card="T001", text="Draft")
        await ui.press("tab")
        page = ui.page()

    assert any("AI comment" in line for line in page)
    assert not any("AI proposal" in line for line in page)


async def test_the_screen_file_has_the_focus_header(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.pilot.pause(PUBLISH_DELAY)
        text = screen_file(root)

    header = text.split("----\n")[0].splitlines()
    assert header == [
        "view: board",
        f"board: {root}",
        "selected_lane: Backlog",
        "selected_card: T001",
        "open_card: none",
        "filter: none",
        "editor: none",
        "ai_cursor: none",
    ]
    assert "Fix login" in text.split("----\n")[1]


async def test_the_screen_file_follows_the_card_view(board: Board, root: Path) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.press("enter")
        await ui.pilot.pause(PUBLISH_DELAY)
        header = screen_file(root).split("----\n")[0]

    assert "view: card\n" in header
    assert "open_card: T001\n" in header


async def test_an_open_editor_is_named_in_the_screen_file(
    board: Board, root: Path
) -> None:
    new_card(board, "Fix login")
    async with running_ui(root) as ui:
        await ui.press("r")
        await ui.pilot.pause(PUBLISH_DELAY)
        header = screen_file(root).split("----\n")[0]

    assert "editor: Card: Rename\n" in header
