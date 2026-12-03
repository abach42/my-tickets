from pathlib import Path

import pytest

from helpers import bridge_of, raw
from mt_runner import Mt
from mytrello.session.bridge import SessionBridge, Verdict
from mytrello.session.proposal import ProposalState


@pytest.fixture
def bridge(mt: Mt, root: Path) -> SessionBridge:
    session = bridge_of(root, mt.ticker)
    session.open(4711)
    mt.environment["MT_ACTOR"] = "ai"
    mt.ok("new", "Fix login", "--lane", "Backlog")
    return session


def test_screen_needs_a_live_session(mt: Mt) -> None:
    result = mt("screen")

    assert (result.code, result.err) == (1, "ERR: no TUI session\n")


@pytest.mark.usefixtures("bridge")
def test_a_session_without_heartbeat_for_10_seconds_is_dead(mt: Mt) -> None:
    mt.ticker.advance(10)

    assert mt("screen").err == "ERR: no TUI session\n"


def test_screen_prints_the_screen_file(mt: Mt, bridge: SessionBridge) -> None:
    bridge.publish_screen("view: board\n----\n┌ Backlog (1) ┐\n")

    assert mt.ok("screen") == ["view: board", "----", "┌ Backlog (1) ┐"]


def test_screen_head_prints_only_the_header(mt: Mt, bridge: SessionBridge) -> None:
    bridge.publish_screen("view: board\nselected_card: T001\n----\nlanes\n")

    assert mt.ok("screen", "--head") == ["view: board", "selected_card: T001"]


@pytest.mark.usefixtures("bridge")
def test_propose_places_a_pending_proposal(mt: Mt) -> None:
    lines = mt.ok("propose", "T001", "move", "Done", "--reason", "Fix deployed.")

    assert lines == ["OK P1 proposed: move T001 Done"]
    assert mt.ok("proposals") == [
        "P1 pending T001 Card: Move to lane… lane=Done | Fix deployed."
    ]


@pytest.mark.usefixtures("bridge")
def test_a_proposal_changes_nothing_on_the_board(mt: Mt) -> None:
    mt.ok("propose", "T001", "move", "Done", "--reason", "r")

    assert mt.ok("board", "--lane", "Backlog") == ["# Backlog", "T001 Fix login |"]


def test_a_card_given_by_title_is_stored_by_id(mt: Mt, bridge: SessionBridge) -> None:
    mt.ok("propose", "Fix login", "urgent", "on", "--reason", "Customer waits.")

    assert bridge.pending()[0].command.card == "T001"


def test_a_mixed_label_change_becomes_two_proposals(
    mt: Mt, bridge: SessionBridge
) -> None:
    mt.ok("label", "T001", "+review")

    lines = mt.ok("propose", "T001", "label", "+bug", "-review", "--reason", "r")

    assert lines == ["OK P1, P2 proposed: label T001 +bug -review"]
    assert [p.command.name for p in bridge.pending()] == [
        "Card: Add label",
        "Card: Remove label",
    ]


def test_a_draft_comment_comes_from_stdin(mt: Mt, bridge: SessionBridge) -> None:
    mt.ok("propose", "T001", "note", "-", "--reason", "r", stdin="Line 1\nLine 2\n")

    assert bridge.pending()[0].command.values["text"] == "Line 1\nLine 2\n"


@pytest.mark.usefixtures("bridge")
def test_a_new_card_is_proposed_without_card(mt: Mt) -> None:
    mt.ok("propose", "-", "new", "Release notes", "--lane", "Backlog", "--reason", "r")

    assert mt.ok("proposals") == [
        "P1 pending - Card: New title=Release notes lane=Backlog | r"
    ]


@pytest.mark.usefixtures("bridge")
def test_ids_count_on_within_the_session(mt: Mt) -> None:
    mt.ok("propose", "T001", "urgent", "on", "--reason", "r")

    assert mt.ok("propose", "T001", "move", "Done", "--reason", "r") == [
        "OK P2 proposed: move T001 Done"
    ]


def test_a_proposal_that_could_never_run_fails(mt: Mt, bridge: SessionBridge) -> None:
    result = mt("propose", "T001", "move", "Nowhere", "--reason", "r")

    assert result.code == 1
    assert result.err.startswith("ERR: ")
    assert bridge.pending() == []


@pytest.mark.usefixtures("bridge")
def test_a_proposal_that_changes_nothing_fails(mt: Mt) -> None:
    result = mt("propose", "T001", "move", "Backlog", "--reason", "r")

    assert "would change nothing" in result.err


@pytest.mark.usefixtures("bridge")
def test_propose_needs_a_reason(mt: Mt) -> None:
    result = mt("propose", "T001", "move", "Done")

    assert result.err == "ERR: mt propose: --reason is required\n"


@pytest.mark.usefixtures("bridge")
def test_propose_is_only_for_the_ai(mt: Mt) -> None:
    mt.environment["MT_ACTOR"] = "human"

    result = mt("propose", "T001", "move", "Done", "--reason", "r")

    assert result.err.startswith("ERR: propose is only for actor ai")


@pytest.mark.usefixtures("bridge")
def test_check_cannot_be_proposed(mt: Mt) -> None:
    result = mt("propose", "-", "check", "--reason", "r")

    assert result.code == 1


@pytest.mark.usefixtures("bridge")
def test_proposals_are_rejected_in_a_none_lane(mt: Mt, root: Path) -> None:
    (root / "Backlog" / ".lane.yaml").write_text("ai: none\n", encoding="utf-8")

    result = mt("propose", "T001", "urgent", "on", "--reason", "r")

    assert result.err == 'ERR: lane "Backlog" does not allow AI changes\n'


def test_proposals_all_lists_settled_ones(mt: Mt, bridge: SessionBridge) -> None:
    mt.ok("propose", "T001", "urgent", "on", "--reason", "r")
    bridge.settle(Verdict("P1", ProposalState.REJECTED))

    assert mt.ok("proposals") == []
    assert mt.ok("proposals", "--all") == ["P1 rejected T001 Card: Mark urgent | r"]


@pytest.mark.usefixtures("bridge")
def test_proposals_are_stored_in_the_session(mt: Mt, root: Path) -> None:
    mt.ok("propose", "T001", "move", "Done", "--reason", "Fix deployed.")

    assert raw(root / ".mt" / "session" / "proposals.yaml") == (
        "proposals:\n"
        "  - id: P1\n"
        '    at: "2026-12-02 10:15"\n'
        "    state: pending\n"
        "    command: 'Card: Move to lane…'\n"
        "    card: T001\n"
        "    args:\n"
        "      lane: Done\n"
        "    reason: Fix deployed.\n"
    )


def test_a_direct_ai_write_in_a_propose_lane_fails(mt: Mt, root: Path) -> None:
    mt.ok("new", "Fix login", "--lane", "Backlog")
    (root / "Backlog" / ".lane.yaml").write_text("ai: propose\n", encoding="utf-8")

    result = mt("--ai", "urgent", "T001", "on")

    assert result.err == ('ERR: lane "Backlog" allows proposals only, use mt propose\n')


def test_context_shows_the_autonomy_of_each_lane(mt: Mt, root: Path) -> None:
    (root / "Backlog" / ".lane.yaml").write_text("ai: propose\n", encoding="utf-8")

    assert "## Backlog (ai: propose)" in mt.ok("context")
