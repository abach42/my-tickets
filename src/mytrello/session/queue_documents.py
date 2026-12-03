"""Adapter: `actions.yaml` and `requests.yaml` as YAML documents (07 §7.6, §7.7)."""

from collections.abc import Sequence
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.action import Action, ActionState
from mytrello.session.documents import arguments_data, read_command
from mytrello.session.proposal import CARD
from mytrello.session.request import Conversation, Message, Request, RequestState
from mytrello.storage.values import block_text, quoted_timestamp, read_text
from mytrello.storage.yaml_store import YamlDocument

ACTIONS = "actions"
REQUESTS = "requests"
MESSAGES = "messages"
LINE_END = "\n"
INVALID = (KeyError, TypeError, ValueError, AttributeError)


def actions_document(actions: Sequence[Action]) -> YamlDocument:
    """`actions.yaml` with all actions of the session."""
    data = CommentedMap()
    data[ACTIONS] = CommentedSeq([_action_data(action) for action in actions])
    return YamlDocument(data)


def read_actions(document: YamlDocument) -> list[Action]:
    """The actions in `actions.yaml`; raises InvalidValueError if invalid."""
    items: Any = document.data.get(ACTIONS) or []
    try:
        return [_action(item) for item in items]
    except INVALID as error:
        raise InvalidValueError(f"invalid actions file: {error}") from error


def conversation_document(conversation: Conversation) -> YamlDocument:
    """`requests.yaml` with the requests and messages of the session."""
    data = CommentedMap()
    data[REQUESTS] = CommentedSeq(
        [_request_data(request) for request in conversation.requests]
    )
    data[MESSAGES] = CommentedSeq(
        [_message_data(message) for message in conversation.messages]
    )
    return YamlDocument(data)


def read_conversation(document: YamlDocument) -> Conversation:
    """The content of `requests.yaml`; raises InvalidValueError if invalid."""
    data: Any = document.data
    try:
        requests = tuple(_request(item) for item in data.get(REQUESTS) or [])
        messages = tuple(_message(item) for item in data.get(MESSAGES) or [])
    except INVALID as error:
        raise InvalidValueError(f"invalid requests file: {error}") from error
    return Conversation(requests, messages)


def _action_data(action: Action) -> Any:
    data = _head(action.id, action.at)
    data["state"] = str(action.state)
    data["command"] = action.command.name
    data[CARD] = action.command.card
    data["args"] = arguments_data(action.command.values)
    _put_text(data, "result", action.result)
    _put_text(data, "error", action.error)
    return data


def _action(data: Any) -> Action:
    return Action(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        state=ActionState(str(data["state"])),
        command=read_command(data),
        result=read_text(data.get("result")),
        error=read_text(data.get("error")),
    )


def _request_data(request: Request) -> Any:
    data = _head(request.id, request.at)
    data["state"] = str(request.state)
    data["delivered"] = request.is_delivered
    data["text"] = _text(request.text)
    data["screen"] = block_text(request.screen)
    _put_text(data, "answer", request.answer)
    return data


def _request(data: Any) -> Request:
    return Request(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        state=RequestState(str(data["state"])),
        text=read_text(data.get("text")),
        screen=read_text(data.get("screen")),
        answer=read_text(data.get("answer")),
        is_delivered=data.get("delivered") is True,
    )


def _message_data(message: Message) -> Any:
    data = _head(message.id, message.at)
    data["re"] = message.re
    data["text"] = _text(message.text)
    return data


def _message(data: Any) -> Message:
    return Message(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        text=read_text(data.get("text")),
        re=read_text(data.get("re")),
    )


def _head(item_id: str, at: Timestamp) -> Any:
    data = CommentedMap()
    data["id"] = item_id
    data["at"] = quoted_timestamp(at)
    return data


def _put_text(data: Any, key: str, text: str) -> None:
    if not text:
        return
    data[key] = _text(text)


def _text(text: str) -> Any:
    if LINE_END not in text:
        return text
    return block_text(text)
