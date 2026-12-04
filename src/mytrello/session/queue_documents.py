"""Adapter: `actions.yaml` and `messages.yaml` as YAML documents (07 §7.6, §7.7)."""

from collections.abc import Sequence
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.action import Action, ActionState
from mytrello.session.documents import arguments_data, read_command
from mytrello.session.message import Message
from mytrello.session.proposal import CARD
from mytrello.storage.values import block_text, quoted_timestamp, read_text
from mytrello.storage.yaml_store import YamlDocument

ACTIONS = "actions"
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


def messages_document(messages: Sequence[Message]) -> YamlDocument:
    """`messages.yaml` with the AI's messages of the session."""
    data = CommentedMap()
    data[MESSAGES] = CommentedSeq([_message_data(message) for message in messages])
    return YamlDocument(data)


def read_messages(document: YamlDocument) -> tuple[Message, ...]:
    """The messages in `messages.yaml`; raises InvalidValueError if invalid."""
    items: Any = document.data.get(MESSAGES) or []
    try:
        return tuple(_message(item) for item in items)
    except INVALID as error:
        raise InvalidValueError(f"invalid messages file: {error}") from error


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


def _message_data(message: Message) -> Any:
    data = _head(message.id, message.at)
    data["text"] = _text(message.text)
    return data


def _message(data: Any) -> Message:
    return Message(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        text=read_text(data.get("text")),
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
