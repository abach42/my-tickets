"""The AI's messages to the human (`mt say`, 07 §7.7)."""

from typing import TYPE_CHECKING

from mytrello.domain.timestamp import Timestamp
from mytrello.session.action_queue import Liveness
from mytrello.session.message import Message, with_message

if TYPE_CHECKING:
    from mytrello.session.files import SessionFiles


class Messenger:
    """Mediator part: the AI says something, the TUI shows it in the activity line."""

    def __init__(self, files: "SessionFiles", session: Liveness) -> None:
        self._files = files
        self._session = session

    def all(self) -> tuple[Message, ...]:
        """All messages of the session, oldest first."""
        return self._files.messages()

    def say(self, text: str, at: Timestamp) -> None:
        """A message to the human."""
        self._session.ensure_alive()
        self._files.write_messages(with_message(self._files.messages(), text, at))
