"""The workflow steps: start, hand over, review, sync."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from mytrello.domain.card import Card

from flow.board import FlowBoard, last_human_note
from flow.config import (
    BACKLOG,
    COLLEAGUES,
    JIRA_BROWSE,
    JIRA_LABEL,
    REVIEW,
    SPRINT_TODO_JQL,
    STATUS_TO_MERGE,
    STATUS_WIP,
    SYNCED_FILE,
    TYPE_COLORS,
    WANTED,
    Colleague,
)
from flow.errors import FlowError

MAX_TITLE = 120
FORBIDDEN = re.compile(r'[\\*?"<>|]')
MARKER = re.compile(r"<\s*([^<>]+?)\s*>")
NO_NAME = "keine Übergabe: die letzte Notiz nennt weder Gregor, Simon noch Tim."


class Jira(Protocol):
    """What the steps need from Jira."""

    def transition(self, key: str, status: str) -> str: ...
    def status(self, key: str) -> str: ...
    def assign(self, key: str, user: str) -> None: ...
    def comment(self, key: str, text: str) -> None: ...
    def search(self, jql: str) -> list[dict[str, Any]]: ...


class MergeRequests(Protocol):
    """What the hand-over needs from GitLab."""

    def find_mr(self, key: str) -> dict[str, Any] | None: ...
    def hand_over(self, mr: dict[str, Any], reviewer: int) -> None: ...


@dataclass(frozen=True)
class Ticket:
    """A card that belongs to a Jira ticket."""

    key: str
    card: Card


def start(board: FlowBoard, jira: Jira, ticket: Ticket) -> None:
    """Backlog → In Progress: the ticket goes to *In Arbeit*."""
    status = jira.transition(ticket.key, STATUS_WIP)
    board.note(ticket.card, f"Jira {ticket.key} → {status}")


def colleague_in(text: str) -> Colleague | None:
    """The colleague the text names first; None if it names none."""
    return next((c for c in COLLEAGUES if c.is_named_in(text)), None)


def hand_over(
    board: FlowBoard, jira: Jira, gitlab: MergeRequests, ticket: Ticket
) -> None:
    """Review → Done: MR and ticket go to the colleague named in the last note."""
    colleague = colleague_in(last_human_note(ticket.card))
    if colleague is None:
        board.note(ticket.card, NO_NAME)
        return
    done = [_to_merge(jira, ticket.key)]
    mr = gitlab.find_mr(ticket.key)
    done.append(_mr_handed_over(gitlab, mr, colleague))
    jira.assign(ticket.key, colleague.jira)
    done.append(f"Jira zugewiesen an {colleague.name}")
    jira.comment(ticket.key, _handover_comment(colleague, mr))
    board.note(ticket.card, f"übergeben an {colleague.name}: " + "; ".join(done) + ".")


def _to_merge(jira: Jira, key: str) -> str:
    if jira.status(key).lower() == STATUS_TO_MERGE.lower():
        return f"Jira bereits {STATUS_TO_MERGE}"
    return f"Jira → {jira.transition(key, STATUS_TO_MERGE)}"


def _mr_handed_over(
    gitlab: MergeRequests, mr: dict[str, Any] | None, colleague: Colleague
) -> str:
    if mr is None:
        return "kein offener MR gefunden"
    gitlab.hand_over(mr, colleague.gitlab)
    return f"MR !{mr['iid']}: Reviewer {colleague.name}, Draft entfernt"


def _handover_comment(colleague: Colleague, mr: dict[str, Any] | None) -> str:
    text = f"Übergabe an {colleague.name} zum Review und Merge."
    if mr is None:
        return text
    return f"{text}\nMR: {mr['web_url']}"


def review(board: FlowBoard, ticket: Ticket, url: str) -> None:
    """`/mr` made the MR: the card goes to Review with the MR link."""
    board.move(ticket.card, REVIEW)
    board.note(board.card(str(ticket.card.id)), f"MR: {url}")


def sync(board: FlowBoard, jira: Jira) -> list[str]:
    """New To-Do tickets of the sprint, assigned to me, go to Backlog (via Wanted).

    Each ticket only once: handled keys are kept in `.mt/flow-synced.txt`, so a
    card the human moves away again stays where it is.
    """
    synced_file = board.root / ".mt" / SYNCED_FILE
    synced = read_keys(synced_file)
    handled = [
        _sync_issue(board, issue)
        for issue in jira.search(SPRINT_TODO_JQL)
        if issue["key"] not in synced
    ]
    write_keys(synced_file, [*synced, *(key for key, _line in handled)])
    return [line for _key, line in handled if line]


def _sync_issue(board: FlowBoard, issue: dict[str, Any]) -> tuple[str, str]:
    key = issue["key"]
    card = board.card_of(key)
    if card is not None and card.lane != WANTED:
        return key, ""
    if card is None:
        card = _new_card(board, issue)
    board.move(card, BACKLOG)
    board.note(board.card(str(card.id)), "aus dem Jira-Sprint übernommen (To Do, mir zugewiesen).")
    return key, f"{key} → {BACKLOG}"


def _new_card(board: FlowBoard, issue: dict[str, Any]) -> Card:
    kind = ticket_type(issue)
    board.ensure_label(JIRA_LABEL, "blue")
    board.ensure_label(kind, TYPE_COLORS[kind])
    title = card_title(f"{issue['key']} {issue['fields']['summary']}")
    text = f"[{issue['key']} in Jira]({JIRA_BROWSE}{issue['key']})\nTyp: {kind}"
    return board.create(title, WANTED, (JIRA_LABEL, kind), text)


def ticket_type(issue: dict[str, Any]) -> str:
    """BUG, FEATURE or HOTFIX, like the cards so far."""
    fields = issue["fields"]
    text = (fields["summary"] + " " + " ".join(fields.get("labels") or [])).lower()
    if "hotfix" in text:
        return "HOTFIX"
    if fields["issuetype"]["name"].lower() in {"bug", "fehler"}:
        return "BUG"
    return "FEATURE"


def card_title(text: str) -> str:
    """A Jira summary made a valid mt title (same rules as the Trello import)."""
    title = MARKER.sub(lambda m: "--" + m.group(1).replace("-", " ") + "--", text)
    for old, new in ((": ", " - "), (":", "-"), ("/", "-"), ("_", "-")):
        title = title.replace(old, new)
    title = FORBIDDEN.sub("", " ".join(title.split()))
    if len(title) > MAX_TITLE:
        title = title[: MAX_TITLE - 1].rsplit(" ", 1)[0] + "…"
    return title.rstrip(". ") or "untitled"


def read_keys(path: Path) -> list[str]:
    """The keys in the file, one per line."""
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip()]


def write_keys(path: Path, keys: list[str]) -> None:
    """Write the keys, one per line, without duplicates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(f"{key}\n" for key in dict.fromkeys(keys))
    path.write_text(text, encoding="utf-8")


def require(ticket: Ticket | None, reference: str) -> Ticket:
    """The ticket, or an error naming what was looked for."""
    if ticket is None:
        raise FlowError(f"keine Karte zu {reference}")
    return ticket
