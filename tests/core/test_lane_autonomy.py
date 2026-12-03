from pathlib import Path

import pytest

from helpers import new_card, run, run_as_ai, titles
from mytrello.core.board import Board
from mytrello.core.pipeline import Mode
from mytrello.core.registry import Arguments
from mytrello.domain.errors import NoChangeError, NotAllowedError

AUTONOMY = "Lane: Set AI autonomy…"


def _set(board: Board, lane: str, level: str) -> None:
    run(board, AUTONOMY, lane=lane, autonomy=level)


def test_the_ai_writes_freely_in_an_act_lane(board: Board) -> None:
    card = new_card(board, "Fix login")

    run_as_ai(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    assert titles(board, "In Progress") == ["Fix login"]


def test_a_propose_lane_rejects_direct_ai_writes(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "propose")

    with pytest.raises(NotAllowedError, match="allows proposals only, use mt propose"):
        run_as_ai(board, "Card: Mark urgent", card=str(card.id))


def test_a_none_lane_rejects_ai_writes(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "none")

    with pytest.raises(NotAllowedError, match='lane "Backlog" does not allow AI'):
        run_as_ai(board, "Card: Add note", card=str(card.id), text="hi")


def test_the_target_lane_of_a_move_must_not_be_none(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "In Progress", "none")

    with pytest.raises(NotAllowedError, match="In Progress"):
        run_as_ai(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")


def test_a_move_into_a_propose_lane_is_allowed(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "In Progress", "propose")

    run_as_ai(board, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    assert titles(board, "In Progress") == ["Fix login"]


def test_a_new_card_counts_against_its_lane(board: Board) -> None:
    _set(board, "Backlog", "propose")

    with pytest.raises(NotAllowedError, match="allows proposals only"):
        run_as_ai(board, "Card: New", title="Idea", lane="Backlog")


def test_the_lane_meaning_counts_against_its_lane(board: Board) -> None:
    _set(board, "Backlog", "none")

    with pytest.raises(NotAllowedError):
        run_as_ai(board, "Lane: Edit meaning", lane="Backlog", text="x")


def test_the_human_is_never_limited(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "none")

    run(board, "Card: Mark urgent", card=str(card.id))

    assert board.card("Fix login").is_urgent


def test_answers_to_ai_tasks_are_always_allowed(board: Board) -> None:
    card = new_card(board, "Fix login")
    run(board, "Card: Ask AI", card=str(card.id), text="Why?")
    _set(board, "Backlog", "none")

    run_as_ai(
        board,
        "Card: Reply",
        card=str(card.id),
        no="1",
        text="Because.",
        outcome="close",
    )

    assert len(board.card("Fix login").worklog.entries) == 2


def test_an_approved_proposal_runs_in_a_none_lane(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "none")

    board.approve("Card: Add note", Arguments({"card": str(card.id), "text": "hi"}))

    assert board.card("Fix login").worklog.entries[0].by == "ai"


def test_a_broken_lane_file_counts_as_none(board: Board, root: Path) -> None:
    card = new_card(board, "Fix login")
    (root / "Backlog" / ".lane.yaml").write_text("ai: [", encoding="utf-8")

    with pytest.raises(NotAllowedError):
        run_as_ai(board, "Card: Mark urgent", card=str(card.id))


def test_trying_out_a_proposal_writes_nothing(board: Board) -> None:
    card = new_card(board, "Fix login")
    arguments = Arguments({"card": str(card.id), "lane": "In Progress"})

    board.try_out("Card: Move to lane…", arguments, Mode.PROPOSE)

    assert titles(board, "Backlog") == ["Fix login"]


def test_a_proposal_is_allowed_in_a_propose_lane(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "propose")

    board.try_out("Card: Mark urgent", Arguments({"card": str(card.id)}), Mode.PROPOSE)

    assert not board.card("Fix login").is_urgent


def test_a_proposal_is_rejected_in_a_none_lane(board: Board) -> None:
    card = new_card(board, "Fix login")
    _set(board, "Backlog", "none")

    with pytest.raises(NotAllowedError):
        board.try_out(
            "Card: Mark urgent", Arguments({"card": str(card.id)}), Mode.PROPOSE
        )


def test_a_proposal_that_changes_nothing_fails(board: Board) -> None:
    card = new_card(board, "Fix login")
    arguments = Arguments({"card": str(card.id), "lane": "Backlog"})

    with pytest.raises(NoChangeError, match="already in Backlog"):
        board.try_out("Card: Move to lane…", arguments, Mode.PROPOSE)
