"""flow: the incc workflow steps on the mt board, started by mt hooks or by hand."""

import argparse
import io
import os
import sys
from collections.abc import Callable
from pathlib import Path

from mytrello.core.discovery import locate_board
from mytrello.domain.errors import MytrelloError

from flow import steps
from flow.ask import ClaudeCli, ask
from flow.board import FlowBoard
from flow.config import ticket_key
from flow.errors import FlowError
from flow.gitlab import GitLab
from flow.jira import JiraCli
from flow.steps import Ticket

ID_VARIABLE = "MT_CARD_ID"
FAILURES = (FlowError, MytrelloError, OSError)

Step = Callable[[FlowBoard, argparse.Namespace], None]


def main() -> int:
    """Run one step; errors go to stderr (the hook log) and, if possible, the card."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    arguments = _parser().parse_args()
    board = FlowBoard.at(locate_board(arguments.board, os.environ, Path.cwd()))
    try:
        arguments.step(board, arguments)
    except FAILURES as error:
        print(f"flow {arguments.name}: {error}", file=sys.stderr)
        _note_error(board, arguments, error)
        return 1
    return 0


def _ticket(board: FlowBoard, arguments: argparse.Namespace) -> Ticket | None:
    """The card of the given key, else the hook's card (MT_CARD_ID).

    None for a hook card without a Jira key: plain cards are left alone.
    """
    if arguments.key:
        return steps.require(_by_key(board, arguments.key), arguments.key)
    card = board.card(os.environ[ID_VARIABLE])
    key = ticket_key(card.title)
    if not key:
        return None
    return Ticket(key, card)


def _by_key(board: FlowBoard, key: str) -> Ticket | None:
    card = board.card_of(key)
    if card is None:
        return None
    return Ticket(key, card)


def _start(board: FlowBoard, arguments: argparse.Namespace) -> None:
    ticket = _ticket(board, arguments)
    if ticket is None:
        return
    steps.start(board, JiraCli(), ticket)


def _handover(board: FlowBoard, arguments: argparse.Namespace) -> None:
    ticket = _ticket(board, arguments)
    if ticket is None:
        return
    steps.hand_over(board, JiraCli(), GitLab(), ticket)


def _review(board: FlowBoard, arguments: argparse.Namespace) -> None:
    ticket = steps.require(_by_key(board, arguments.key), arguments.key)
    steps.review(board, ticket, arguments.url)
    print(f"OK {arguments.key} -> Review")


def _sync(board: FlowBoard, _arguments: argparse.Namespace) -> None:
    for line in steps.sync(board, JiraCli()):
        print(line)


def _ask(board: FlowBoard, _arguments: argparse.Namespace) -> None:
    print(ask(board, os.environ, ClaudeCli()))


AI_MARKERS = ("ai generated", "generated with", "claude", "co-authored-by")


def _text(arguments: argparse.Namespace) -> str:
    """The text of `-t` or the UTF-8 file of `-f`; refuses AI markers (iron rule)."""
    text = arguments.text
    if arguments.file:
        text = Path(arguments.file).read_text(encoding="utf-8")
    text = (text or "").strip()
    if not text:
        raise FlowError("kein Text (-t oder -f)")
    lowered = text.lower()
    found = [marker for marker in AI_MARKERS if marker in lowered]
    if found:
        raise FlowError(f"Text enthält KI-Kennzeichen: {found[0]!r}")
    return text


def _mr_show(_board: FlowBoard, arguments: argparse.Namespace) -> None:
    mr = GitLab().mr(arguments.mr)
    print(f"!{mr['iid']} {mr['title']}\n{mr['web_url']}\n\n{mr.get('description') or ''}")


def _mr_describe(_board: FlowBoard, arguments: argparse.Namespace) -> None:
    gitlab = GitLab()
    mr = gitlab.mr(arguments.mr)
    gitlab.describe(mr, _text(arguments))
    print(f"OK !{mr['iid']} Beschreibung ersetzt")


def _mr_comment(_board: FlowBoard, arguments: argparse.Namespace) -> None:
    gitlab = GitLab()
    mr = gitlab.mr(arguments.mr)
    gitlab.comment(mr, _text(arguments))
    print(f"OK !{mr['iid']} kommentiert")


def _note_error(board: FlowBoard, arguments: argparse.Namespace, error: Exception) -> None:
    try:
        ticket = _ticket(board, arguments)
    except (*FAILURES, KeyError):
        return
    if ticket is None:
        return
    board.note(ticket.card, f"{arguments.name} fehlgeschlagen: {error}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="flow", description=__doc__)
    parser.add_argument("--board", help="board root (default: MT_BOARD, then like mt)")
    sub = parser.add_subparsers(dest="name", required=True)
    hooks: tuple[tuple[str, Step, str], ...] = (
        ("start", _start, "Jira -> In Arbeit (Hook Backlog -> In Progress)"),
        ("handover", _handover, "MR + Jira an den Kollegen der letzten Notiz (Hook Review -> Done)"),
    )
    for name, step, help_text in hooks:
        command = sub.add_parser(name, help=help_text)
        command.add_argument("key", nargs="?", help="Jira-Key; sonst die Karte des Hooks")
        command.set_defaults(step=step)
    review = sub.add_parser("review", help="/mr: Karte nach Review, MR-Link als Notiz")
    review.add_argument("key")
    review.add_argument("url")
    review.set_defaults(step=_review)
    sync = sub.add_parser("sync", help="neue To-Do-Tickets des Sprints nach Backlog")
    sync.set_defaults(step=_sync, key=None)
    show = sub.add_parser("mr-show", help="MR anzeigen: Titel, Link, Beschreibung")
    show.add_argument("mr", help="!455, 455 oder Jira-Key")
    show.set_defaults(step=_mr_show, key=None)
    mr_writes: tuple[tuple[str, Step, str], ...] = (
        ("mr-describe", _mr_describe, "MR-Beschreibung ersetzen"),
        ("mr-comment", _mr_comment, "Kommentar an den MR"),
    )
    for name, step, help_text in mr_writes:
        command = sub.add_parser(name, help=help_text)
        command.add_argument("mr", help="!455, 455 oder Jira-Key")
        command.add_argument("-t", "--text")
        command.add_argument("-f", "--file", help="UTF-8-Datei mit dem Text")
        command.set_defaults(step=step, key=None)
    asking = sub.add_parser("ask", help="Claude beantwortet KI-Kommentare der Karte (Hook ask)")
    asking.set_defaults(step=_ask, key=None)
    return parser
