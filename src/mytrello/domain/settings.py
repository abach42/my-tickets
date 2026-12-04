"""Board settings from `.board.yaml` (01 §1.6) and the label palette (02 §2.3)."""

from dataclasses import dataclass, field
from enum import StrEnum

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.hooks import Hooks
from mytrello.domain.lane import DONE
from mytrello.domain.names import name_key

DEFAULT_MIN_COLUMN_WIDTH = 20
LOWEST_MIN_COLUMN_WIDTH = 16
DEFAULT_COLLAPSED = (DONE,)


class LabelColor(StrEnum):
    """Fixed label palette; undefined labels are shown in gray."""

    RED = "red"
    ORANGE = "orange"
    YELLOW = "yellow"
    GREEN = "green"
    BLUE = "blue"
    PURPLE = "purple"
    GRAY = "gray"


def parse_color(text: str) -> LabelColor:
    """The palette color of the given name."""
    try:
        return LabelColor(text)
    except ValueError as error:
        palette = ", ".join(LabelColor)
        message = f"unknown color {text!r}; use one of {palette}"
        raise InvalidValueError(message) from error


def validate_min_column_width(width: int) -> None:
    """Raise if the minimum column width is below the lowest allowed value."""
    if width >= LOWEST_MIN_COLUMN_WIDTH:
        return
    message = f"minimum column width must be at least {LOWEST_MIN_COLUMN_WIDTH}"
    raise InvalidValueError(message)


@dataclass(frozen=True)
class BoardSettings:
    """Content of `.board.yaml`, with defaults for missing keys."""

    description: str = ""
    lanes: tuple[str, ...] = ()
    labels: dict[str, LabelColor] = field(default_factory=dict)
    min_column_width: int = DEFAULT_MIN_COLUMN_WIDTH
    collapsed: tuple[str, ...] = DEFAULT_COLLAPSED
    hooks: Hooks = Hooks()

    def color_of(self, label: str) -> LabelColor:
        """Color of a label; undefined labels are gray."""
        return self.labels.get(label, LabelColor.GRAY)

    def defines(self, label: str) -> bool:
        """Whether the label is defined on the board."""
        return label in self.labels

    def is_collapsed(self, lane: str) -> bool:
        """Whether the lane is shown as a narrow strip."""
        return name_key(lane) in {name_key(name) for name in self.collapsed}
