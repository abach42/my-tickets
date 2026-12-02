"""Where things live inside a board directory (01 §1.1)."""

from dataclasses import dataclass
from pathlib import Path

from mytrello.domain.names import to_file_stem

BOARD_FILE = ".board.yaml"
LANE_FILE = ".lane.yaml"
TOOL_DIRECTORY = ".mt"


@dataclass(frozen=True)
class BoardLayout:
    """Paths of the board file, lanes and cards below one board root."""

    root: Path

    @property
    def board_file(self) -> Path:
        """Path of `.board.yaml`."""
        return self.root / BOARD_FILE

    @property
    def tool_directory(self) -> Path:
        """Path of `.mt` (undo store, live session; phase 5)."""
        return self.root / TOOL_DIRECTORY

    def lane_directory(self, name: str) -> Path:
        """Directory of a new lane with the given display name."""
        return self.root / to_file_stem(name)

    @staticmethod
    def lane_file(directory: Path) -> Path:
        """Path of `.lane.yaml` inside a lane directory."""
        return directory / LANE_FILE
