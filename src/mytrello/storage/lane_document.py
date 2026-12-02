"""Typed access to the mapping of `.lane.yaml` (01 §1.4)."""

from pathlib import Path
from typing import Any

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.lane import Autonomy, Lane
from mytrello.storage.values import block_text, read_text
from mytrello.storage.yaml_store import YamlDocument

MEANING = "meaning"
AI = "ai"


class LaneDocument:
    """Adapter: reads the lane contract from and applies changes to `.lane.yaml`."""

    def __init__(self, document: YamlDocument) -> None:
        self._document = document
        self._data: Any = document.data

    @property
    def document(self) -> YamlDocument:
        """The underlying YAML document, ready to be written."""
        return self._document

    def to_lane(self, name: str, directory: Path) -> Lane:
        """The lane described by this document; raises InvalidValueError if invalid."""
        meaning = read_text(self._data.get(MEANING))
        return Lane(name, directory, meaning, _autonomy(self._data.get(AI)))

    def set_meaning(self, text: str) -> None:
        """Replace the meaning; empty text removes it."""
        self._data.pop(MEANING, None)
        if not text:
            return
        self._data.insert(0, MEANING, block_text(text))

    def set_autonomy(self, autonomy: Autonomy) -> None:
        """Set how far the AI may go in this lane."""
        self._data[AI] = str(autonomy)


def _autonomy(value: Any) -> Autonomy:
    if value is None:
        return Autonomy.ACT
    try:
        return Autonomy(str(value))
    except ValueError as error:
        raise InvalidValueError(f"invalid AI autonomy {value!r}") from error
