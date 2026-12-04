from pathlib import Path

import pytest

from mytrello.core.board import Board
from mytrello.core.registry import Arguments
from mytrello.domain.actor import Actor
from mytrello.domain.worklog import TaskState
from mytrello.wiring import Ports, board_at

from flow.ask import LOCK_SUFFIX, SESSION_SUFFIX, STATE_DIRECTORY, ask
from flow.board import FlowBoard, SilentReport


class FakeClaude:
    """Answers every open comment to the AI on the card like the AI would (`mt reply`)."""

    def __init__(self, board: Board, card: str) -> None:
        self.board = board
        self.card = card
        self.calls: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path) -> int:
        self.calls.append(arguments)
        for task in self.board.card(self.card).worklog.tasks_in(TaskState.OPEN):
            values = {"card": self.card, "no": str(task.no), "text": "Erledigt.", "outcome": "close"}
            self.board.run("Card: Reply", Arguments(values), Actor.AI)
        return 0


@pytest.fixture
def board(tmp_path: Path) -> Board:
    board = board_at(tmp_path, Ports(report=SilentReport()))
    board.run("Board: Init", Arguments({"lanes": ("Backlog",)}), Actor.HUMAN)
    board.run("Card: New", Arguments({"title": "INCA-1 Fix", "lane": "Backlog"}), Actor.HUMAN)
    return board


def comment(board: Board, text: str) -> None:
    board.run("Card: Ask AI", Arguments({"card": "INCA-1 Fix", "text": text}), Actor.HUMAN)


def card_id(board: Board) -> str:
    return str(board.card("INCA-1 Fix").id)


def state(board: Board) -> Path:
    return board.root / ".mt" / STATE_DIRECTORY


def test_a_comment_starts_a_conversation_and_gets_a_reply(board: Board) -> None:
    comment(board, "Was hängt?")
    claude = FakeClaude(board, card_id(board))

    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)

    [arguments] = claude.calls
    session = (state(board) / f"{card_id(board)}{SESSION_SUFFIX}").read_text(encoding="utf-8")
    assert arguments[arguments.index("--session-id") + 1] == session
    assert "Open comments to the AI on this card: #1" in arguments[1]
    assert board.card("INCA-1 Fix").worklog.entries[0].state is TaskState.DONE
    assert not (state(board) / f"{card_id(board)}{LOCK_SUFFIX}").exists()


def test_a_later_comment_on_the_card_resumes_the_conversation(board: Board) -> None:
    claude = FakeClaude(board, card_id(board))
    comment(board, "Entwurf?")
    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)
    comment(board, "Nein, bitte das Frontend erwähnen")

    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)

    first, second = claude.calls
    assert second[second.index("--resume") + 1] == first[first.index("--session-id") + 1]


def test_without_open_comments_no_claude_starts(board: Board) -> None:
    claude = FakeClaude(board, card_id(board))

    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)

    assert claude.calls == []


def test_while_claude_answers_a_second_hook_leaves_the_comment_to_it(board: Board) -> None:
    comment(board, "Was hängt?")
    state(board).mkdir(parents=True)
    (state(board) / f"{card_id(board)}{LOCK_SUFFIX}").touch()
    claude = FakeClaude(board, card_id(board))

    message = ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)

    assert claude.calls == []
    assert "already answering" in message


def test_claude_runs_on_the_cheap_model_unless_flow_ask_model_says_otherwise(
    board: Board, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = FakeClaude(board, card_id(board))
    comment(board, "Erste Frage")
    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)
    monkeypatch.setenv("FLOW_ASK_MODEL", "sonnet")
    comment(board, "Zweite Frage")

    ask(FlowBoard(board), {"MT_CARD_ID": card_id(board)}, claude)

    first, second = claude.calls
    assert first[first.index("--model") + 1] == "haiku"
    assert second[second.index("--model") + 1] == "sonnet"
