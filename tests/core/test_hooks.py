from pathlib import Path

import pytest

from helpers import RecordingLauncher, new_card, run, run_as_ai
from mytrello.core.board import Board
from mytrello.domain.hooks import TimerHook
from mytrello.wiring import Ports, timer_hooks

HOOKS = """hooks:
  move:
    - from: Backlog
      to: In Progress
      run: flow start
  every:
    - minutes: 15
      run: flow sync
"""


@pytest.fixture
def hooked(board: Board, root: Path) -> Board:
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write(HOOKS)
    return board


def test_a_matching_move_starts_the_hook_with_the_card_in_the_environment(
    hooked: Board, root: Path, launcher: RecordingLauncher
) -> None:
    card = new_card(hooked, "INCA-1 Fix login")

    run(hooked, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    [launch] = launcher.launched
    assert launch.command == "flow start"
    assert launch.environment == {
        "MT_BOARD": str(root),
        "MT_CARD_ID": "T001",
        "MT_CARD_TITLE": "INCA-1 Fix login",
        "MT_FROM": "Backlog",
        "MT_TO": "In Progress",
    }
    assert launch.log == root / ".mt" / "hooks.log"


def test_a_sideways_move_starts_the_hook_too(
    hooked: Board, launcher: RecordingLauncher
) -> None:
    card = new_card(hooked, "Fix login")

    run(hooked, "Card: Move right", card=str(card.id))

    assert [launch.command for launch in launcher.launched] == ["flow start"]


def test_a_move_of_the_ai_starts_the_hook_too(
    hooked: Board, launcher: RecordingLauncher
) -> None:
    card = new_card(hooked, "Fix login")

    run_as_ai(hooked, "Card: Move to lane…", card=str(card.id), lane="In Progress")

    assert len(launcher.launched) == 1


def test_other_moves_start_nothing(hooked: Board, launcher: RecordingLauncher) -> None:
    card = new_card(hooked, "Fix login")

    run(hooked, "Card: Move to lane…", card=str(card.id), lane="Done")

    assert launcher.launched == []


def test_writes_without_a_move_start_nothing(
    hooked: Board, launcher: RecordingLauncher
) -> None:
    card = new_card(hooked, "Fix login")

    run(hooked, "Card: Mark urgent", card=str(card.id))

    assert launcher.launched == []


@pytest.mark.usefixtures("hooked")
def test_timer_hooks_are_read_and_fired(root: Path, ports: Ports) -> None:
    launcher = ports.launcher
    assert isinstance(launcher, RecordingLauncher)
    timers = timer_hooks(root, ports)

    [hook] = timers.timers()
    timers.fire(hook)

    assert hook == TimerHook(15, "flow sync")
    assert launcher.launched[0].environment == {"MT_BOARD": str(root)}


def test_a_hook_without_run_is_reported_by_check(board: Board, root: Path) -> None:
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write("hooks:\n  move:\n    - {from: Backlog, to: Done}\n")

    messages = [problem.message for problem in board.problems()]

    assert any("hook needs 'run'" in message for message in messages)


@pytest.fixture
def asking(board: Board, root: Path) -> Board:
    with (root / ".board.yaml").open("a", encoding="utf-8") as board_file:
        board_file.write("hooks:\n  ask:\n    - run: ask-claude\n")
    return board


def test_a_comment_to_the_ai_starts_the_ask_hook_with_the_comment(
    asking: Board, root: Path, launcher: RecordingLauncher
) -> None:
    card = new_card(asking, "INCA-1 Fix login")

    run(asking, "Card: Ask AI", card=str(card.id), text="Why does it fail?")

    [launch] = launcher.launched
    assert launch.command == "ask-claude"
    assert launch.environment == {
        "MT_BOARD": str(root),
        "MT_CARD_ID": "T001",
        "MT_CARD_TITLE": "INCA-1 Fix login",
        "MT_ENTRY_NO": "1",
        "MT_TEXT": "Why does it fail?",
    }


def test_a_note_starts_no_ask_hook(asking: Board, launcher: RecordingLauncher) -> None:
    card = new_card(asking, "Fix login")

    run(asking, "Card: Add note", card=str(card.id), text="Reproduced.")

    assert launcher.launched == []
