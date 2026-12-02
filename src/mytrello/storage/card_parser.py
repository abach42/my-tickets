"""Parsing of the raw mapping of a card file into the domain card."""

from pathlib import Path
from typing import Any

from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId
from mytrello.domain.errors import InvalidValueError
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog
from mytrello.storage.values import read_int, read_names, read_text, read_timestamp


class CardParser:
    """Turns the raw mapping of a card file into a Card; raises InvalidValueError."""

    def __init__(self, data: Any) -> None:
        self._data = data

    def card(self, title: str, lane: str, path: Path) -> Card:
        """The card stored in the mapping."""
        try:
            return self._card(title, lane, path)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise InvalidValueError(f"invalid card content: {error}") from error

    def _card(self, title: str, lane: str, path: Path) -> Card:
        data = self._data
        return Card(
            title=title,
            lane=lane,
            path=path,
            id=_card_id(data.get("id")),
            rank=_optional_int(data.get("rank"), "rank"),
            labels=read_names(data.get("labels")),
            is_urgent=data.get("urgent") is True,
            created=read_timestamp(data.get("created")),
            updated=read_timestamp(data.get("updated")),
            description=read_text(data.get("description")),
            worklog=_worklog(data.get("worklog")),
        )


def _card_id(value: Any) -> CardId | None:
    if value is None:
        return None
    return CardId(str(value))


def _optional_int(value: Any, name: str) -> int | None:
    if value is None:
        return None
    return read_int(value, name)


def _worklog(value: Any) -> Worklog:
    if value is None:
        return Worklog()
    if not isinstance(value, list):
        raise InvalidValueError("worklog must be a list")
    return Worklog(tuple(_entry(item) for item in value))


def _entry(item: Any) -> Entry:
    at = read_timestamp(item["at"])
    if at is None:
        raise InvalidValueError("worklog entry without time")
    return Entry(
        no=read_int(item["no"], "no"),
        at=at,
        by=Actor(item["by"]),
        type=EntryType(item["type"]),
        text=read_text(item.get("text")),
        state=_state(item.get("state")),
        re=_optional_int(item.get("re"), "re"),
    )


def _state(value: Any) -> TaskState | None:
    if value is None:
        return None
    return TaskState(value)
