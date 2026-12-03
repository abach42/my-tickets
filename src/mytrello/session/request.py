"""Summon: the human's requests about the screen and the AI's messages (07 §7.7)."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

from mytrello.domain.numbering import next_id
from mytrello.domain.timestamp import Timestamp

REQUEST_PREFIX = "R"
MESSAGE_PREFIX = "M"


class RequestState(StrEnum):
    """Whether the AI has answered a request."""

    OPEN = "open"
    ANSWERED = "answered"


@dataclass(frozen=True)
class Request:
    """A question or request of the human, with the screen it was asked about.

    `is_delivered` is set once `mt watch` handed it to the AI, so the next
    `mt watch` waits for a new one.
    """

    id: str
    at: Timestamp
    state: RequestState
    text: str
    screen: str
    answer: str = ""
    is_delivered: bool = False

    @property
    def is_waiting(self) -> bool:
        """Open and not yet handed to the AI."""
        return self.state is RequestState.OPEN and not self.is_delivered

    def delivered(self) -> "Request":
        """The request after `mt watch` printed it."""
        return replace(self, is_delivered=True)

    def answered(self, answer: str) -> "Request":
        """The request with the AI's text answer."""
        return replace(self, state=RequestState.ANSWERED, answer=answer)


@dataclass(frozen=True)
class Message:
    """A text of the AI for the human (`mt say`); `re` names the request answered."""

    id: str
    at: Timestamp
    text: str
    re: str = ""


@dataclass(frozen=True)
class Conversation:
    """Content of `requests.yaml`: the requests and the messages of the session."""

    requests: tuple[Request, ...] = ()
    messages: tuple[Message, ...] = ()

    def asked(self, text: str, screen: str, at: Timestamp) -> "Conversation":
        """With one more open request."""
        ids = (request.id for request in self.requests)
        request = Request(
            next_id(REQUEST_PREFIX, ids), at, RequestState.OPEN, text, screen
        )
        return replace(self, requests=(*self.requests, request))

    def said(self, text: str, re: str, at: Timestamp) -> "Conversation":
        """With one more message; the request it answers is answered."""
        ids = (message.id for message in self.messages)
        message = Message(next_id(MESSAGE_PREFIX, ids), at, text, re)
        requests = tuple(_answered(request, message) for request in self.requests)
        return Conversation(requests, (*self.messages, message))

    def delivering(self, request_id: str) -> "Conversation":
        """With the request marked as handed to the AI."""
        requests = tuple(_delivered(request, request_id) for request in self.requests)
        return replace(self, requests=requests)


def waiting(requests: Iterable[Request]) -> list[Request]:
    """Open requests not yet handed to the AI, oldest first."""
    return [request for request in requests if request.is_waiting]


def _answered(request: Request, message: Message) -> Request:
    if request.id != message.re:
        return request
    return request.answered(message.text)


def _delivered(request: Request, request_id: str) -> Request:
    if request.id != request_id:
        return request
    return request.delivered()
