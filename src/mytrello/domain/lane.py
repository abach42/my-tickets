"""Lanes, fixed lanes, lane meaning and lane order (01 §1.2-1.4)."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path

from mytrello.domain.errors import FileProblem
from mytrello.domain.names import name_key

PENDING = "Pending"
DONE = "Done"
FIXED_LANES = (PENDING, DONE)
FIXED_LANE_KEYS = frozenset(name_key(lane) for lane in FIXED_LANES)
DEFAULT_MEANINGS = {
    PENDING: (
        "Waiting for an action of a person outside the user's sphere of influence.\n"
        "Nothing can be done here until that person acts."
    ),
    DONE: "Finished. Do not work on these cards any more unless asked to.",
}


class Autonomy(StrEnum):
    """How far the AI may go in a lane (07 §7.5); enforced from phase 5 on."""

    ACT = "act"
    PROPOSE = "propose"
    NONE = "none"


class Side(IntEnum):
    """Direction of a sideways move; the value is the offset in the lane order."""

    LEFT = -1
    RIGHT = 1


@dataclass(frozen=True)
class Lane:
    """One lane: its display name, directory and contract for the AI."""

    name: str
    directory: Path
    meaning: str = ""
    autonomy: Autonomy = Autonomy.ACT
    error: FileProblem | None = None

    @property
    def is_fixed(self) -> bool:
        """Whether this is `Pending` or `Done`."""
        return is_fixed_lane(self.name)


def is_fixed_lane(name: str) -> bool:
    """Whether the name denotes one of the fixed lanes."""
    return name_key(name) in FIXED_LANE_KEYS


def arrange_lanes(configured: Sequence[str], on_disk: Sequence[str]) -> list[str]:
    """Display order: configured, then the rest alphabetically, fixed lanes last."""
    existing = {name_key(name): name for name in on_disk if not is_fixed_lane(name)}
    listed = [
        existing[name_key(name)] for name in configured if name_key(name) in existing
    ]
    listed_keys = {name_key(name) for name in listed}
    rest = [name for key, name in existing.items() if key not in listed_keys]
    return [*_unique(listed), *sorted(rest, key=name_key), *FIXED_LANES]


def _unique(names: list[str]) -> list[str]:
    return list(dict.fromkeys(names))
