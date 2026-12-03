from pathlib import Path

import pytest

from helpers import START, FixedTicker, bridge_of
from mytrello.domain.errors import NoSessionError, NotFoundError, SessionRunningError
from mytrello.session.bridge import SessionBridge, Verdict
from mytrello.session.proposal import ProposalState, ProposedCommand
from mytrello.tui.watcher import BoardWatcher


@pytest.fixture
def ticker() -> FixedTicker:
    return FixedTicker()


@pytest.fixture
def bridge(tmp_path: Path, ticker: FixedTicker) -> SessionBridge:
    return bridge_of(tmp_path, ticker)


def test_an_opened_session_is_alive(bridge: SessionBridge) -> None:
    bridge.open(1)

    assert bridge.is_alive()


def test_a_second_session_refuses_to_open(bridge: SessionBridge) -> None:
    bridge.open(1)

    with pytest.raises(SessionRunningError):
        bridge.open(2)


def test_a_stale_session_is_replaced(
    bridge: SessionBridge, ticker: FixedTicker
) -> None:
    bridge.open(1)
    bridge.publish_screen("old")
    ticker.advance(30)

    bridge.open(2)

    assert bridge.is_alive()
    assert bridge.screen() == ""


def test_the_heartbeat_keeps_the_session_alive(
    bridge: SessionBridge, ticker: FixedTicker
) -> None:
    bridge.open(1)
    ticker.advance(8)
    bridge.beat()
    ticker.advance(8)

    assert bridge.is_alive()


def test_closing_removes_the_session_directory(
    bridge: SessionBridge, tmp_path: Path
) -> None:
    bridge.open(1)

    bridge.close()

    assert not (tmp_path / ".mt" / "session").exists()


def test_without_a_session_proposals_fail(bridge: SessionBridge) -> None:
    with pytest.raises(NoSessionError, match="no TUI session"):
        bridge.propose([ProposedCommand("Card: Mark urgent")], "r", START)


def test_settling_records_the_state(bridge: SessionBridge) -> None:
    bridge.open(1)
    bridge.propose([ProposedCommand("Card: Mark urgent", {"card": "T001"})], "r", START)

    bridge.settle(Verdict("P1", ProposalState.FAILED, "card gone"))

    proposal = bridge.proposals()[0]
    assert (proposal.state, proposal.error) == (ProposalState.FAILED, "card gone")
    assert bridge.pending() == []


def test_settling_an_unknown_proposal_fails(bridge: SessionBridge) -> None:
    bridge.open(1)

    with pytest.raises(NotFoundError):
        bridge.settle(Verdict("P9", ProposalState.REJECTED))


def test_the_watcher_sees_new_proposals(bridge: SessionBridge, tmp_path: Path) -> None:
    bridge.open(1)
    watcher = BoardWatcher(tmp_path, (bridge.watched_file,))
    seen: list[bool] = []

    class Listener:
        def on_board_changed(self) -> None:
            seen.append(True)

    watcher.subscribe(Listener())
    bridge.propose([ProposedCommand("Card: Mark urgent", {"card": "T001"})], "r", START)
    watcher.poll()

    assert seen == [True]


def test_the_watcher_ignores_the_screen_file(
    bridge: SessionBridge, tmp_path: Path
) -> None:
    bridge.open(1)
    watcher = BoardWatcher(tmp_path, (bridge.watched_file,))
    seen: list[bool] = []

    class Listener:
        def on_board_changed(self) -> None:
            seen.append(True)

    watcher.subscribe(Listener())
    bridge.publish_screen("view: board")
    watcher.poll()

    assert seen == []
