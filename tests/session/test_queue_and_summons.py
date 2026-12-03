from pathlib import Path

import pytest

from helpers import START, FixedTicker, bridge_of
from mytrello.domain.errors import NoSessionError, NotAllowedError, NotFoundError
from mytrello.session.action import ActionState, Outcome
from mytrello.session.bridge import SessionBridge
from mytrello.session.proposal import ProposedCommand
from mytrello.session.request import RequestState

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


def test_a_request_waits_until_it_is_delivered(bridge: SessionBridge) -> None:
    bridge.summons.ask("What is stuck?", "view: board\n----\n", START)
    request = bridge.summons.next_waiting()
    assert request is not None

    bridge.summons.deliver(request.id)

    assert (request.id, request.text) == ("R1", "What is stuck?")
    assert request.screen == "view: board\n----"
    assert bridge.summons.next_waiting() is None


def test_saying_with_re_answers_the_request(bridge: SessionBridge) -> None:
    bridge.summons.ask("What is stuck?", "s", START)

    bridge.summons.say("Two cards wait for review.", "R1", START)

    [request] = bridge.summons.requests()
    [message] = bridge.summons.messages()
    assert (request.state, request.answer) == (
        RequestState.ANSWERED,
        "Two cards wait for review.",
    )
    assert (message.id, message.re) == ("M1", "R1")


def test_saying_without_re_is_a_plain_message(bridge: SessionBridge) -> None:
    bridge.summons.say("3 proposals ready.\nSee Backlog.", "", START)

    [message] = bridge.summons.messages()

    assert (message.text, message.re) == ("3 proposals ready.\nSee Backlog.", "")


def test_answering_an_unknown_request_fails(bridge: SessionBridge) -> None:
    with pytest.raises(NotFoundError, match="request R4 not found"):
        bridge.summons.say("x", "R4", START)
