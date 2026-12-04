from pathlib import Path

import pytest

from helpers import RecordingListener, RecordingReport, bridge_of
from mt_runner import Mt
from mytrello.domain.actor import Actor
from mytrello.domain.errors import MytrelloError
from mytrello.session.action import ActionState, Outcome
from mytrello.session.bridge import SessionBridge
from mytrello.wiring import Ports, open_board


@pytest.fixture
def bridge(mt: Mt, root: Path) -> SessionBridge:
    session = bridge_of(root, mt.ticker)
    session.open(4711)
    mt.environment["MT_ACTOR"] = "ai"
    mt.ok("new", "Fix login", "--lane", "Backlog")
    return session


def tui_runs_actions(mt: Mt, root: Path, bridge: SessionBridge) -> None:
    """While `mt act` waits, the TUI runs the queued actions as the AI."""
    board = open_board(root, Ports(report=RecordingReport(), clock=mt.clock))
    listener = RecordingListener()
    board.subscribe(listener)

    def run_queued() -> None:
        for action in bridge.queue.queued():
            command = action.command
            try:
                board.run(command.name, command.arguments(), Actor.AI)
            except MytrelloError as error:
                failed = Outcome(action.id, ActionState.FAILED, error=str(error))
                bridge.queue.settle(failed)
                continue
            summary = listener.events[-1].summary
            bridge.queue.settle(Outcome(action.id, ActionState.DONE, summary))

    mt.ticker.hooks.append(run_queued)


def test_act_waits_for_the_tui_and_confirms(
    mt: Mt, root: Path, bridge: SessionBridge
) -> None:
    tui_runs_actions(mt, root, bridge)

    lines = mt.ok("act", "T001", "move", "Done")

    assert lines == ["OK T001 moved Backlog -> Done"]
    assert bridge.queue.action("A1").state is ActionState.DONE


def test_act_writes_nothing_itself(mt: Mt, bridge: SessionBridge) -> None:
    mt.ticker.hooks.append(bridge.queue.cancel_queued)

    mt("act", "T001", "move", "Done")

    assert mt.ok("board", "--lane", "Backlog") == ["# Backlog", "T001 Fix login |"]


def test_a_cancelled_action_fails(mt: Mt, bridge: SessionBridge) -> None:
    mt.ticker.hooks.append(bridge.queue.cancel_queued)

    result = mt("act", "T001", "urgent", "on")

    assert result.err == "ERR: A1 cancelled: cancelled by human\n"


def test_act_is_refused_while_paused(mt: Mt, bridge: SessionBridge) -> None:
    bridge.pause()

    result = mt("act", "T001", "urgent", "on")

    assert (result.code, result.err) == (1, "ERR: paused by human\n")


def test_act_respects_lane_autonomy_before_queueing(
    mt: Mt, bridge: SessionBridge
) -> None:
    mt.environment["MT_ACTOR"] = "human"
    mt.ok("lane-meaning", "Backlog", "Inbox")
    _set_autonomy(mt, "Backlog", "propose")
    mt.environment["MT_ACTOR"] = "ai"

    result = mt("act", "T001", "urgent", "on")

    assert "allows proposals only" in result.err
    assert bridge.queue.actions() == []


def test_act_needs_a_live_session(mt: Mt) -> None:
    mt.environment["MT_ACTOR"] = "ai"

    assert mt("act", "-", "new", "X", "--lane", "Backlog").err == (
        "ERR: no TUI session\n"
    )


def test_act_is_only_for_the_ai(mt: Mt, bridge: SessionBridge) -> None:
    mt.environment["MT_ACTOR"] = "human"

    assert "only for actor ai" in mt("act", "T001", "urgent", "on").err
    assert bridge.queue.actions() == []


def test_a_direct_ai_write_can_be_undone_later(
    mt: Mt, root: Path, bridge: SessionBridge
) -> None:
    tui_runs_actions(mt, root, bridge)
    mt.ok("act", "-", "new", "Release notes", "--lane", "Backlog")

    entries = (root / ".mt" / "undo" / "undo.yaml").read_text(encoding="utf-8")

    assert "Card: New" in entries


def test_say_reads_a_long_text_from_stdin(mt: Mt, bridge: SessionBridge) -> None:
    lines = mt.ok("say", "-", stdin="Line one\nLine two\n")

    assert lines == ["OK said"]
    assert bridge.messages.all()[0].text == "Line one\nLine two"


@pytest.mark.usefixtures("bridge")
def test_say_needs_a_text(mt: Mt) -> None:
    assert mt("say").err == "ERR: mt say: no text given\n"


@pytest.mark.usefixtures("bridge")
def test_context_adds_the_copilot_rules_while_a_session_runs(mt: Mt) -> None:
    lines = mt.ok("context")

    assert any("resume only after the human resumes" in line for line in lines)
    assert any("with `mt reply`" in line for line in lines)


def test_context_without_session_has_only_the_cli_rules(mt: Mt) -> None:
    lines = mt.ok("context")

    assert lines[-1].startswith("7. ")


def _set_autonomy(mt: Mt, lane: str, level: str) -> None:
    path = mt.cwd / lane / ".lane.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(f"{text}ai: {level}\n", encoding="utf-8")
