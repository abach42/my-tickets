"""Typed access to the mapping of a card file in the fixed key order (02, 03)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId
from mytrello.domain.errors import NotFoundError
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, TaskState
from mytrello.storage.card_parser import CardParser
from mytrello.storage.values import block_text, flow_list, quoted_timestamp, reorder
from mytrello.storage.yaml_store import LF, YamlDocument

ID = "id"
RANK = "rank"
LABELS = "labels"
URGENT = "urgent"
CREATED = "created"
UPDATED = "updated"
DESCRIPTION = "description"
WORKLOG = "worklog"
CARD_KEYS = (ID, RANK, LABELS, URGENT, CREATED, UPDATED, DESCRIPTION)
STATE = "state"
LANE = "lane"
TITLE = "title"


class CardDocument:
    """Adapter: reads a card from and applies changes to the raw mapping of its file."""

    def __init__(self, document: YamlDocument) -> None:
        self._document = document
        self._data: Any = document.data

    @property
    def document(self) -> YamlDocument:
        """The underlying YAML document, ready to be written."""
        return self._document

    def to_card(self, title: str, lane: str, path: Path) -> Card:
        """The card in this document; raises InvalidValueError if invalid."""
        return CardParser(self._data).card(title, lane, path)

    def set_id(self, card_id: CardId) -> None:
        """Set the card id."""
        self._data[ID] = str(card_id)

    def set_rank(self, rank: int) -> None:
        """Set the manual order rank."""
        self._data[RANK] = rank

    def set_labels(self, labels: Sequence[str]) -> None:
        """Set the labels; an empty list removes the key."""
        self._data.pop(LABELS, None)
        if not labels:
            return
        self._data[LABELS] = flow_list(labels)

    def set_urgent(self, is_urgent: bool) -> None:
        """Mark urgent (`urgent: true`) or clear it (key removed)."""
        self._data.pop(URGENT, None)
        if not is_urgent:
            return
        self._data[URGENT] = True

    def set_created(self, timestamp: Timestamp) -> None:
        """Set the creation time."""
        self._data[CREATED] = quoted_timestamp(timestamp)

    def set_updated(self, timestamp: Timestamp) -> None:
        """Set the time of the last write."""
        self._data[UPDATED] = quoted_timestamp(timestamp)

    def set_description(self, text: str) -> None:
        """Replace the description; empty text removes the key."""
        self._data.pop(DESCRIPTION, None)
        if not text:
            return
        self._data[DESCRIPTION] = block_text(text)

    def append_entry(self, entry: Entry) -> None:
        """Append a worklog entry at the end of the file."""
        if self._data.get(WORKLOG) is None:
            self._data[WORKLOG] = CommentedSeq()
        self._data[WORKLOG].append(_entry_mapping(entry))

    def set_task_state(self, no: int, state: TaskState) -> None:
        """Change the state of an AI task; the only change of an existing entry."""
        matches = [
            item for item in self._data.get(WORKLOG) or [] if item.get("no") == no
        ]
        if not matches:
            raise NotFoundError(f"worklog entry #{no} not found")
        matches[0][STATE] = str(state)

    def excerpt(self, card: Card, tail: int | None) -> YamlDocument:
        """A read-only copy with `lane` and `title` on top (`mt card`).

        With `tail`, the worklog is limited to its last `tail` entries.
        """
        data = CommentedMap({LANE: card.lane, TITLE: card.title})
        data.update(self._data)
        if tail is not None and data.get(WORKLOG) is not None:
            entries = data[WORKLOG]
            data[WORKLOG] = CommentedSeq(entries[max(len(entries) - tail, 0) :])
        return YamlDocument(data, LF)

    def normalise(self) -> None:
        """Fixed keys first in spec order, unknown keys next, `worklog` always last."""
        unknown = [key for key in self._data if key not in (*CARD_KEYS, WORKLOG)]
        reorder(self._data, [*CARD_KEYS, *unknown, WORKLOG])


def _entry_mapping(entry: Entry) -> Any:
    fields: dict[str, Any] = {
        "no": entry.no,
        "at": quoted_timestamp(entry.at),
        "by": str(entry.by),
        "type": str(entry.type),
        STATE: entry.state,
        "re": entry.re,
        "text": block_text(entry.text),
    }
    present = {key: _plain(value) for key, value in fields.items() if value is not None}
    return CommentedMap(present)


def _plain(value: Any) -> Any:
    if isinstance(value, TaskState):
        return str(value)
    return value
