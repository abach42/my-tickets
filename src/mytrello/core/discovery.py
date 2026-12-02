"""Finding the board root (01 §1.7)."""

from collections.abc import Mapping
from pathlib import Path

from mytrello.domain.errors import BoardNotFoundError
from mytrello.storage.layout import BOARD_FILE

BOARD_VARIABLE = "MT_BOARD"


def locate_board(
    option: str | None, environment: Mapping[str, str], start: Path
) -> Path:
    """`--board`, then `MT_BOARD`, then the first parent of `start` with a board."""
    explicit = option or environment.get(BOARD_VARIABLE)
    if explicit:
        return _board_or_raise(Path(explicit))
    for directory in (start, *start.parents):
        if (directory / BOARD_FILE).is_file():
            return directory
    raise BoardNotFoundError(f"no {BOARD_FILE} found in {start} or its parents")


def _board_or_raise(root: Path) -> Path:
    if (root / BOARD_FILE).is_file():
        return root
    raise BoardNotFoundError(f"{root} is not a board (no {BOARD_FILE})")
