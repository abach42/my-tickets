from pathlib import Path
from typing import Any

import pytest

from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.wiring import Ports, board_at

from flow import steps
from flow.board import FlowBoard, SilentReport
from flow.steps import Ticket


class FakeJira:
    def __init__(self, status: str = "Aufgaben", issues: list[dict[str, Any]] | None = None) -> None:
        self.current = status
        self.issues = issues or []
        self.calls: list[tuple[str, ...]] = []

    def transition(self, key: str, status: str) -> str:
        self.calls.append(("transition", key, status))
        self.current = status
        return status

    def status(self, key: str) -> str:
        return self.current

    def assign(self, key: str, user: str) -> None:
        self.calls.append(("assign", key, user))

    def comment(self, key: str, text: str) -> None:
        self.calls.append(("comment", key, text))

    def search(self, jql: str) -> list[dict[str, Any]]:
        return self.issues


class FakeGitLab:
    def __init__(self, mr: dict[str, Any] | None) -> None:
        self.mr = mr
        self.handed: list[str] = []

    def find_mr(self, key: str) -> dict[str, Any] | None:
        return self.mr

    def hand_over(self, mr: dict[str, Any], reviewer: str) -> None:
        self.handed.append(reviewer)


MR = {"iid": 442, "web_url": "http://iatgit/mr/442", "title": "Draft: INCA-1 x", "source_branch": "f"}


def issue(key: str, summary: str, kind: str = "Story") -> dict[str, Any]:
    return {"key": key, "fields": {"summary": summary, "issuetype": {"name": kind}, "labels": []}}


@pytest.fixture
def board(tmp_path: Path) -> FlowBoard:
    root = tmp_path / "board"
    lanes = ("Wanted", "Backlog", "In Progress", "Review")
    ports = Ports(report=SilentReport())
    board_at(root, ports).run("Board: Init", Arguments({"lanes": lanes}), Actor.HUMAN)
    return FlowBoard.at(root)


def card(board: FlowBoard, title: str, lane: str = "Backlog") -> Ticket:
    created = board.create(title, lane, (), "")
    return Ticket(title.split()[0], created)


def notes(board: FlowBoard, title: str) -> list[str]:
    return [entry.text for entry in board.card(title).worklog.entries]


def human_note(board: FlowBoard, ticket: Ticket, text: str) -> Ticket:
    board._run("Card: Add note", card=str(ticket.card.id), text=text)  # noqa: SLF001
    return Ticket(ticket.key, board.card(str(ticket.card.id)))


def test_start_moves_the_ticket_to_in_arbeit(board: FlowBoard) -> None:
    jira = FakeJira()

    steps.start(board, jira, card(board, "INCA-1 Fix login"))

    assert jira.calls == [("transition", "INCA-1", "In Arbeit")]
    assert notes(board, "INCA-1 Fix login") == ["flow: Jira INCA-1 → In Arbeit"]


def test_handover_goes_to_the_colleague_of_the_last_note(board: FlowBoard) -> None:
    jira, gitlab = FakeJira("In Arbeit"), FakeGitLab(MR)
    ticket = human_note(board, card(board, "INCA-1 Fix login", "Review"), "Bitte an Simon.")

    steps.hand_over(board, jira, gitlab, ticket)

    assert gitlab.handed == ["SimonSchneider"]
    assert ("transition", "INCA-1", "To Merge") in jira.calls
    assert ("assign", "INCA-1", "schneider") in jira.calls
    assert notes(board, "INCA-1 Fix login")[-1] == (
        "flow: übergeben an Simon Schneider: Jira → To Merge; MR !442: Reviewer "
        "Simon Schneider, Draft entfernt; Jira zugewiesen an Simon Schneider."
    )


def test_handover_without_a_name_changes_nothing(board: FlowBoard) -> None:
    jira, gitlab = FakeJira(), FakeGitLab(MR)
    ticket = human_note(board, card(board, "INCA-1 Fix login", "Review"), "Fertig.")

    steps.hand_over(board, jira, gitlab, ticket)

    assert (jira.calls, gitlab.handed) == ([], [])
    assert notes(board, "INCA-1 Fix login")[-1].startswith("flow: keine Übergabe")


def test_handover_ignores_notes_flow_wrote(board: FlowBoard) -> None:
    ticket = human_note(board, card(board, "INCA-1 Fix login", "Review"), "an Tim")
    board.note(ticket.card, "Jira INCA-1 → In Arbeit")
    ticket = Ticket("INCA-1", board.card("INCA-1 Fix login"))
    gitlab = FakeGitLab(None)

    steps.hand_over(board, FakeJira("To Merge"), gitlab, ticket)

    assert "übergeben an Tim Geppert: Jira bereits To Merge; kein offener MR gefunden" in (
        notes(board, "INCA-1 Fix login")[-1]
    )


def test_review_moves_the_card_and_notes_the_mr(board: FlowBoard) -> None:
    ticket = card(board, "INCA-1 Fix login", "In Progress")

    steps.review(board, ticket, "http://iatgit/mr/442")

    moved = board.card("INCA-1 Fix login")
    assert moved.lane == "Review"
    assert notes(board, "INCA-1 Fix login") == ["flow: MR: http://iatgit/mr/442"]


def test_sync_creates_new_tickets_via_wanted_in_backlog(board: FlowBoard) -> None:
    jira = FakeJira(issues=[issue("INCA-7", "Login: fails for <no-code> users", "Bug")])

    lines = steps.sync(board, jira)

    created = board.card("INCA-7 Login - fails for --no code-- users")
    assert lines == ["INCA-7 → Backlog"]
    assert (created.lane, created.labels) == ("Backlog", ("jira", "BUG"))


def test_sync_moves_a_wanted_card_to_backlog(board: FlowBoard) -> None:
    card(board, "INCA-7 Old title", "Wanted")

    steps.sync(board, FakeJira(issues=[issue("INCA-7", "New title")]))

    assert board.card("INCA-7 Old title").lane == "Backlog"


def test_sync_leaves_cards_in_other_lanes_alone(board: FlowBoard) -> None:
    card(board, "INCA-7 Fix login", "In Progress")

    assert steps.sync(board, FakeJira(issues=[issue("INCA-7", "x")])) == []
    assert board.card("INCA-7 Fix login").lane == "In Progress"


def test_sync_handles_each_ticket_only_once(board: FlowBoard) -> None:
    jira = FakeJira(issues=[issue("INCA-7", "Fix login")])
    steps.sync(board, jira)
    board.move(board.card("INCA-7 Fix login"), "Wanted")

    steps.sync(board, jira)

    assert board.card("INCA-7 Fix login").lane == "Wanted"


def test_long_titles_are_cut_at_a_word() -> None:
    title = steps.card_title("INCA-1 " + "word " * 40)

    assert len(title) <= 120
    assert title.endswith("word…")
