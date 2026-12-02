"""Conversion between domain values and YAML scalars in the fixed style (04 §4.2)."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.scalarstring import DoubleQuotedScalarString, LiteralScalarString

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.timestamp import Timestamp

LINE_END = "\n"


def block_text(text: str) -> Any:
    """Free text as literal block scalar (`|`); empty text as an empty string."""
    if not text:
        return ""
    return LiteralScalarString(text.rstrip(LINE_END) + LINE_END)


def read_text(value: Any) -> str:
    """Free text from YAML, without the final line break of a block scalar."""
    if value is None:
        return ""
    return str(value).rstrip(LINE_END)


def quoted_timestamp(timestamp: Timestamp) -> Any:
    """Timestamp as double-quoted string, never as a YAML timestamp."""
    return DoubleQuotedScalarString(str(timestamp))


def read_timestamp(value: Any) -> Timestamp | None:
    """Timestamp from YAML; hand-written unquoted timestamps are accepted."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return Timestamp.of(value)
    return Timestamp(str(value))


def flow_list(items: Iterable[str]) -> Any:
    """List written inline (`[a, b]`)."""
    sequence = CommentedSeq(list(items))
    sequence.fa.set_flow_style()
    return sequence


def read_names(value: Any) -> tuple[str, ...]:
    """List of names from YAML; a missing list is empty."""
    if value is None:
        return ()
    if isinstance(value, list):
        return tuple(str(item) for item in value)
    raise InvalidValueError(f"expected a list, found {value!r}")


def read_int(value: Any, name: str) -> int:
    """Integer field; booleans and text are rejected."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise InvalidValueError(f"{name} must be an integer, found {value!r}")


def read_mapping(value: Any, name: str) -> Any:
    """Nested mapping; a missing one is empty."""
    if value is None:
        return CommentedMap()
    if isinstance(value, dict):
        return value
    raise InvalidValueError(f"{name} must be a mapping, found {value!r}")


def reorder(mapping: Any, order: Iterable[str]) -> None:
    """Move the given keys, where present, to the end in the given order."""
    for key in order:
        if key in mapping:
            mapping.move_to_end(key)
