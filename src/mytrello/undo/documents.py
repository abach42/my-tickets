"""Adapter: `undo.yaml` as YAML document (07 §7.6)."""

from collections.abc import Sequence
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.timestamp import Timestamp
from mytrello.storage.values import quoted_timestamp, read_text
from mytrello.storage.yaml_store import YamlDocument
from mytrello.undo.entry import PathKind, PathState, TouchedPath, UndoEntry

ENTRIES = "entries"
DIGEST = "sha256"


def undo_document(entries: Sequence[UndoEntry]) -> YamlDocument:
    """`undo.yaml` with all entries, oldest first."""
    data = CommentedMap()
    data[ENTRIES] = CommentedSeq([_entry_data(entry) for entry in entries])
    return YamlDocument(data)


def read_entries(document: YamlDocument) -> list[UndoEntry]:
    """The entries of `undo.yaml`; raises InvalidValueError if invalid."""
    items: Any = document.data.get(ENTRIES) or []
    try:
        return [_entry(item) for item in items]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise InvalidValueError(f"invalid undo file: {error}") from error


def _entry_data(entry: UndoEntry) -> Any:
    data = CommentedMap()
    data["id"] = entry.id
    data["at"] = quoted_timestamp(entry.at)
    data["command"] = entry.command
    data["card"] = entry.card
    data["summary"] = entry.summary
    data["paths"] = CommentedSeq([_path_data(touched) for touched in entry.paths])
    return data


def _path_data(touched: TouchedPath) -> Any:
    data = CommentedMap()
    data["path"] = touched.path
    data["before"] = str(touched.before)
    data["after"] = str(touched.after.kind)
    if touched.after.digest:
        data[DIGEST] = touched.after.digest
    data.fa.set_flow_style()
    return data


def _entry(data: Any) -> UndoEntry:
    return UndoEntry(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        command=str(data["command"]),
        card=read_text(data.get("card")),
        summary=read_text(data.get("summary")),
        paths=tuple(_touched(item) for item in data.get("paths") or []),
    )


def _touched(data: Any) -> TouchedPath:
    after = PathState(PathKind(str(data["after"])), read_text(data.get(DIGEST)))
    return TouchedPath(str(data["path"]), PathKind(str(data["before"])), after)
