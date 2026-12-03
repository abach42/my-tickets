"""Summon: the human asks about the screen, the AI answers (07 §7.7)."""

from typing import TYPE_CHECKING

from mytrello.domain.errors import NotFoundError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.action_queue import Liveness
from mytrello.session.request import Message, Request, waiting

if TYPE_CHECKING:
    from mytrello.session.files import SessionFiles


class Summons:
    """Mediator part: requests of the human (`?`), messages of the AI (`mt say`)."""

    def __init__(self, files: "SessionFiles", session: Liveness) -> None:
        self._files = files
        self._session = session

    def ask(self, text: str, screen: str, at: Timestamp) -> None:
        """The human's request about the screen it was asked on."""
        conversation = self._files.conversation()
        self._files.write_conversation(conversation.asked(text, screen, at))

    def requests(self) -> tuple[Request, ...]:
        """All requests of the session, oldest first."""
        return self._files.conversation().requests

    def messages(self) -> tuple[Message, ...]:
        """All messages of the AI in the session, oldest first."""
        return self._files.conversation().messages

    def next_waiting(self) -> Request | None:
        """The oldest open request not yet handed to the AI."""
        self._session.ensure_alive()
        return next(iter(waiting(self.requests())), None)

    def deliver(self, request_id: str) -> None:
        """Mark the request as handed to the AI by `mt watch`."""
        conversation = self._files.conversation()
        self._files.write_conversation(conversation.delivering(request_id))

    def say(self, text: str, re: str, at: Timestamp) -> None:
        """A message to the human; with `re`, it answers that request."""
        self._session.ensure_alive()
        conversation = self._files.conversation()
        known = [request.id for request in conversation.requests]
        if re and re not in known:
            raise NotFoundError(f"request {re} not found")
        self._files.write_conversation(conversation.said(text, re, at))
