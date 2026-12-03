"""The session bridge between the running TUI and the AI (07 §7.2, Mediator)."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from mytrello.domain.errors import NoSessionError, NotFoundError, SessionRunningError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.action_queue import ActionQueue
from mytrello.session.files import SessionFiles
from mytrello.session.heartbeat import SessionInfo, Ticker
from mytrello.session.proposal import (
    Proposal,
    ProposalState,
    ProposedCommand,
    next_proposal_id,
    pending,
)
from mytrello.session.summons import Summons

NO_SESSION = "no TUI session"
SESSION_RUNNING = "a TUI session is already running on this board"


@dataclass(frozen=True)
class Verdict:
    """The human's decision on a proposal, or why it could not run."""

    proposal: str
    state: ProposalState
    error: str = ""


class SessionBridge:
    """Mediator: the TUI and the AI exchange screen and proposals only through here.

    The TUI opens, beats, publishes the screen and settles proposals; the AI
    reads the screen and places proposals. Neither knows the other.
    """

    def __init__(self, files: SessionFiles, ticker: Ticker) -> None:
        self._files = files
        self._ticker = ticker

    def is_alive(self) -> bool:
        """Whether a TUI session runs on the board."""
        info = self._files.info()
        return info is not None and info.is_alive(self._ticker.now())

    def open(self, pid: int) -> None:
        """Start the TUI's session; a stale one is replaced, a live one refuses."""
        if self.is_alive():
            raise SessionRunningError(SESSION_RUNNING)
        self._files.remove()
        now = self._ticker.now()
        self._files.write_info(SessionInfo(pid, now, now))

    def beat(self) -> None:
        """Renew the heartbeat."""
        info = self._files.info()
        if info is None:
            return
        self._files.write_info(info.beating(self._ticker.now()))

    def close(self) -> None:
        """End the session: its directory is removed."""
        self._files.remove()

    def publish_screen(self, text: str) -> None:
        """Replace `screen.txt` with what the TUI shows now."""
        self._files.write_screen(text)

    def screen(self) -> str:
        """`screen.txt` for the AI."""
        self.ensure_alive()
        return self._files.screen()

    def propose(
        self, commands: Sequence[ProposedCommand], reason: str, at: Timestamp
    ) -> list[Proposal]:
        """Add one pending proposal per command; returns them with their ids."""
        self.ensure_alive()
        known = self._files.proposals()
        added: list[Proposal] = []
        for command in commands:
            proposal_id = next_proposal_id([*known, *added])
            state = ProposalState.PENDING
            added.append(Proposal(proposal_id, at, state, command, reason))
        self._files.write_proposals([*known, *added])
        return added

    def proposals(self) -> list[Proposal]:
        """All proposals of the session for the AI, oldest first."""
        self.ensure_alive()
        return self._files.proposals()

    def pending(self) -> list[Proposal]:
        """The proposals waiting for the human; none without a session file."""
        return pending(self._files.proposals())

    def settle(self, verdict: Verdict) -> None:
        """Record the human's decision (or the failure) on a proposal."""
        proposals = self._files.proposals()
        ids = [proposal.id for proposal in proposals]
        if verdict.proposal not in ids:
            raise NotFoundError(f"proposal {verdict.proposal} not found")
        index = ids.index(verdict.proposal)
        proposals[index] = proposals[index].settled(verdict.state, verdict.error)
        self._files.write_proposals(proposals)

    @property
    def queue(self) -> ActionQueue:
        """The AI's actions the TUI executes (07 §7.6)."""
        return ActionQueue(self._files, self)

    @property
    def summons(self) -> Summons:
        """The human's `?` requests and the AI's messages (07 §7.7)."""
        return Summons(self._files, self)

    @property
    def watched_files(self) -> tuple[Path, ...]:
        """The files the TUI watches: proposals, actions, requests."""
        files = self._files
        return (files.proposals_file, files.actions_file, files.requests_file)

    def is_paused(self) -> bool:
        """Whether the human has paused the AI's actions."""
        info = self._files.info()
        return info is not None and info.is_ai_paused

    def pause(self) -> None:
        """Pause the AI: `mt act` fails until the human resumes."""
        self._set_pause(is_paused=True)

    def resume(self) -> None:
        """Let the AI act again."""
        self._set_pause(is_paused=False)

    def ensure_alive(self) -> None:
        """Raise NoSessionError unless a TUI session runs on the board."""
        if self.is_alive():
            return
        raise NoSessionError(NO_SESSION)

    def _set_pause(self, *, is_paused: bool) -> None:
        info = self._files.info()
        if info is None:
            return
        self._files.write_info(info.pausing(is_paused))
