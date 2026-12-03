"""The files of a session in the `session` directory below `.mt` (07 §7.2)."""

import shutil
from pathlib import Path

from mytrello.domain.errors import MytrelloError
from mytrello.session.action import Action
from mytrello.session.documents import (
    proposals_document,
    read_proposals,
    read_session,
    session_document,
)
from mytrello.session.heartbeat import SessionInfo
from mytrello.session.proposal import Proposal
from mytrello.session.queue_documents import (
    actions_document,
    conversation_document,
    read_actions,
    read_conversation,
)
from mytrello.session.request import Conversation
from mytrello.storage.yaml_store import DocumentStore, replace_atomically

SESSION_DIRECTORY = "session"
SESSION_FILE = "session.yaml"
SCREEN_FILE = "screen.txt"
PROPOSALS_FILE = "proposals.yaml"
ACTIONS_FILE = "actions.yaml"
REQUESTS_FILE = "requests.yaml"
ENCODING = "utf-8"


class SessionFiles:
    """Repository: reads and writes the session files; every write is atomic."""

    def __init__(self, tool_directory: Path, store: DocumentStore) -> None:
        self._directory = tool_directory / SESSION_DIRECTORY
        self._store = store

    @property
    def proposals_file(self) -> Path:
        """Path of `proposals.yaml` (watched by the TUI)."""
        return self._directory / PROPOSALS_FILE

    def info(self) -> SessionInfo | None:
        """The content of `session.yaml`; None if missing or unreadable."""
        path = self._directory / SESSION_FILE
        if not path.is_file():
            return None
        try:
            return read_session(self._store.read(path))
        except MytrelloError:
            return None

    def write_info(self, info: SessionInfo) -> None:
        """Write `session.yaml`, creating the session directory if needed."""
        self._directory.mkdir(parents=True, exist_ok=True)
        self._store.write(self._directory / SESSION_FILE, session_document(info))

    def proposals(self) -> list[Proposal]:
        """All proposals of the session; none if the file is missing."""
        if not self.proposals_file.is_file():
            return []
        return read_proposals(self._store.read(self.proposals_file))

    def write_proposals(self, proposals: list[Proposal]) -> None:
        """Replace `proposals.yaml`."""
        self._store.write(self.proposals_file, proposals_document(proposals))

    @property
    def actions_file(self) -> Path:
        """Path of `actions.yaml` (watched by the TUI)."""
        return self._directory / ACTIONS_FILE

    @property
    def requests_file(self) -> Path:
        """Path of `requests.yaml` (watched by the TUI)."""
        return self._directory / REQUESTS_FILE

    def actions(self) -> list[Action]:
        """All actions of the session; none if the file is missing."""
        if not self.actions_file.is_file():
            return []
        return read_actions(self._store.read(self.actions_file))

    def write_actions(self, actions: list[Action]) -> None:
        """Replace `actions.yaml`."""
        self._store.write(self.actions_file, actions_document(actions))

    def conversation(self) -> Conversation:
        """Requests and messages of the session; none if the file is missing."""
        if not self.requests_file.is_file():
            return Conversation()
        return read_conversation(self._store.read(self.requests_file))

    def write_conversation(self, conversation: Conversation) -> None:
        """Replace `requests.yaml`."""
        self._store.write(self.requests_file, conversation_document(conversation))

    def screen(self) -> str:
        """The content of `screen.txt`; empty before the TUI wrote it."""
        path = self._directory / SCREEN_FILE
        if not path.is_file():
            return ""
        return path.read_text(encoding=ENCODING)

    def write_screen(self, text: str) -> None:
        """Replace `screen.txt`."""
        replace_atomically(self._directory / SCREEN_FILE, text.encode(ENCODING))

    def remove(self) -> None:
        """Delete the session directory with all its files, if there is one."""
        if not self._directory.exists():
            return
        shutil.rmtree(self._directory)
