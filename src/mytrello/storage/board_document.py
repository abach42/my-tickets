"""Typed access to the mapping of `.board.yaml` (01 §1.6)."""

from collections.abc import Sequence
from typing import Any

from ruamel.yaml.comments import CommentedMap

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.settings import (
    DEFAULT_COLLAPSED,
    DEFAULT_MIN_COLUMN_WIDTH,
    BoardSettings,
    LabelColor,
    parse_color,
)
from mytrello.storage.hook_values import HOOKS, read_hooks
from mytrello.storage.values import (
    block_text,
    flow_list,
    read_int,
    read_mapping,
    read_names,
    read_text,
)
from mytrello.storage.yaml_store import YamlDocument

DESCRIPTION = "description"
LANES = "lanes"
LABELS = "labels"
VIEW = "view"
MIN_COLUMN_WIDTH = "min_column_width"
COLLAPSED = "collapsed"


class BoardDocument:
    """Adapter: reads the settings from and applies changes to `.board.yaml`."""

    def __init__(self, document: YamlDocument) -> None:
        self._document = document
        self._data: Any = document.data

    @property
    def document(self) -> YamlDocument:
        """The underlying YAML document, ready to be written."""
        return self._document

    def to_settings(self) -> BoardSettings:
        """The settings in this document; raises InvalidValueError if invalid."""
        try:
            return self._settings()
        except (TypeError, ValueError, AttributeError) as error:
            raise InvalidValueError(f"invalid board settings: {error}") from error

    def set_description(self, text: str) -> None:
        """Replace the board description; empty text removes it."""
        self._data.pop(DESCRIPTION, None)
        if not text:
            return
        self._data.insert(0, DESCRIPTION, block_text(text))

    def set_lanes(self, lanes: Sequence[str]) -> None:
        """Set the configured lane order."""
        self._data[LANES] = flow_list(lanes)

    def set_label(self, name: str, color: LabelColor) -> None:
        """Define a label or change its color, keeping its position."""
        self._labels()[name] = str(color)

    def rename_label(self, old: str, new: str) -> None:
        """Rename a label definition in place."""
        labels = self._labels()
        position = list(labels).index(old)
        color = labels.pop(old)
        labels.insert(position, new, color)

    def remove_label(self, name: str) -> None:
        """Delete a label definition."""
        self._labels().pop(name, None)

    def set_min_column_width(self, width: int) -> None:
        """Set the minimum lane width of the board view."""
        self._view()[MIN_COLUMN_WIDTH] = width

    def set_collapsed(self, lanes: Sequence[str]) -> None:
        """Set the lanes shown as narrow strips."""
        self._view()[COLLAPSED] = flow_list(lanes)

    def _settings(self) -> BoardSettings:
        view = read_mapping(self._data.get(VIEW), VIEW)
        labels = read_mapping(self._data.get(LABELS), LABELS)
        return BoardSettings(
            description=read_text(self._data.get(DESCRIPTION)),
            lanes=read_names(self._data.get(LANES)),
            labels={
                str(name): parse_color(str(color)) for name, color in labels.items()
            },
            min_column_width=read_int(
                view.get(MIN_COLUMN_WIDTH, DEFAULT_MIN_COLUMN_WIDTH), MIN_COLUMN_WIDTH
            ),
            collapsed=read_names(view.get(COLLAPSED, list(DEFAULT_COLLAPSED))),
            hooks=read_hooks(self._data.get(HOOKS)),
        )

    def _labels(self) -> Any:
        return self._section(LABELS)

    def _view(self) -> Any:
        return self._section(VIEW)

    def _section(self, key: str) -> Any:
        if self._data.get(key) is None:
            self._data[key] = CommentedMap()
        return self._data[key]
