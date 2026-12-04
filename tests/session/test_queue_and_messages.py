from pathlib import Path

import pytest

from helpers import START, FixedTicker, bridge_of
from mytrello.domain.errors import NoSessionError, NotAllowedError, NotFoundError
from mytrello.session.action import ActionState, Outcome
from mytrello.session.bridge import SessionBridge
from mytrello.session.proposal import ProposedCommand

URGENT = ProposedCommand("Card: Mark urgent", {"card": "T001"})
NOTE = ProposedCommand("Card: Add note", {"card": "T001", "text": "a\nb"})


@pytest.fixture
def bridge(tmp_path: Path) -> SessionBridge:
    session = bridge_of(tmp_path, FixedTicker())
    session.open(1)
    return session


def test_queued_actions_get_ids_and_keep_their_command(bridge: SessionBridge) -> None:
    bridge.queue.enqueue([URGENT, NOTE], START)

    actions = bridge.queue.queued()

    assert [action.id for action in actions] == ["A1", "A2"]
    assert actions[1].command == NOTE


def test_a_settled_action_keeps_its_result(bridge: SessionBridge) -> None:
    bridge.queue.enqueue([URGENT], START)

    bridge.queue.settle(Outcome("A1", ActionState.DONE, "T001 urgent"))

    action = bridge.queue.action("A1")
    assert (action.state, action.result) == (ActionState.DONE, "T001 urgent")
    assert bridge.queue.queued() == []


def test_settling_an_unknown_action_fails(bridge: SessionBridge) -> None:
    with pytest.raises(NotFoundError, match="action A9 not found"):
        bridge.queue.settle(Outcome("A9", ActionState.DONE))


def test_cancelling_cancels_only_queued_actions(bridge: SessionBridge) -> None:
    bridge.queue.enqueue([URGENT, NOTE], START)
    bridge.queue.settle(Outcome("A1", ActionState.DONE, "ok"))

    bridge.queue.cancel_queued()

    states = [action.state for action in bridge.queue.actions()]
    assert states == [ActionState.DONE, ActionState.CANCELLED]
    assert bridge.queue.action("A2").error == "cancelled by human"


def test_a_paused_session_refuses_new_actions(bridge: SessionBridge) -> None:
    bridge.pause()

    with pytest.raises(NotAllowedError, match="paused by human"):
        bridge.queue.enqueue([URGENT], START)


def test_resuming_ends_the_pause(bridge: SessionBridge) -> None:
    bridge.pause()

    bridge.resume()

    assert not bridge.is_paused()


def test_the_heartbeat_keeps_the_pause(bridge: SessionBridge) -> None:
    bridge.pause()

    bridge.beat()

    assert bridge.is_paused()


def test_actions_need_a_live_session(tmp_path: Path) -> None:
    bridge = bridge_of(tmp_path / "other", FixedTicker())

    with pytest.raises(NoSessionError):
        bridge.queue.enqueue([URGENT], START)


def test_saying_adds_a_message(bridge: SessionBridge) -> None:
    bridge.messages.say("3 proposals ready.\nSee Backlog.", START)
    bridge.messages.say("Done.", START)

    first, second = bridge.messages.all()

    assert (first.id, first.text) == ("M1", "3 proposals ready.\nSee Backlog.")
    assert second.id == "M2"
