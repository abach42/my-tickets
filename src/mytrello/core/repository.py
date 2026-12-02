"""Reading the board from disk on every call; no cache, no index (04 §4.3)."""

from pathlib import Path

from mytrello.domain.errors import (
    InvalidValueError,
    MytrelloError,
    NotFoundError,
    UnparsableFileError,
)
from mytrello.domain.lane import Lane, arrange_lanes
from mytrello.domain.names import from_file_stem, is_hidden, name_key
from mytrello.domain.settings import BoardSettings
from mytrello.storage.board_document import BoardDocument
from mytrello.storage.lane_document import LaneDocument
from mytrello.storage.layout import BoardLayout
from mytrello.storage.yaml_store import DocumentStore, YamlDocument


class BoardRepository:
    """Repository: board settings and lanes as found on disk right now."""

    def __init__(self, layout: BoardLayout, store: DocumentStore) -> None:
        self._layout = layout
        self._store = store

    @property
    def layout(self) -> BoardLayout:
        """Paths of this board."""
        return self._layout

    @property
    def store(self) -> DocumentStore:
        """Document store used for reading (and by commands for staging)."""
        return self._store

    def board_document(self) -> BoardDocument:
        """`.board.yaml` for changing it; raises if it does not parse."""
        path = self._layout.board_file
        if not path.exists():
            return BoardDocument(YamlDocument())
        document = BoardDocument(self._store.read(path))
        _settings_or_raise(document, path)
        return document

    def settings(self) -> BoardSettings:
        """Board settings; defaults if `.board.yaml` is missing or broken."""
        try:
            return self.board_document().to_settings()
        except MytrelloError:
            return BoardSettings()

    def lanes(self) -> list[Lane]:
        """All lanes in display order; fixed lanes last."""
        directories = {from_file_stem(path.name): path for path in self.directories()}
        order = arrange_lanes(self.settings().lanes, list(directories))
        return [self._lane(name, directories) for name in order]

    def lane(self, reference: str) -> Lane:
        """The lane with the given display or directory name (case-insensitive)."""
        key = name_key(from_file_stem(reference))
        matches = [lane for lane in self.lanes() if name_key(lane.name) == key]
        if not matches:
            raise NotFoundError(f"lane {reference!r} not found")
        return matches[0]

    def lane_document(self, lane: Lane) -> LaneDocument:
        """`.lane.yaml` of a lane for changing it; raises if it does not parse."""
        path = self._layout.lane_file(lane.directory)
        if not path.exists():
            return LaneDocument(YamlDocument())
        document = LaneDocument(self._store.read(path))
        _lane_or_raise(document, lane, path)
        return document

    def directories(self) -> list[Path]:
        """All lane directories on disk."""
        root = self._layout.root
        if not root.is_dir():
            return []
        return [path for path in root.iterdir() if _is_lane_directory(path)]

    def _lane(self, name: str, directories: dict[str, Path]) -> Lane:
        directory = directories.get(name, self._layout.lane_directory(name))
        try:
            return self.lane_document(Lane(name, directory)).to_lane(name, directory)
        except UnparsableFileError as error:
            return Lane(name, directory, error=error.details)


def _is_lane_directory(path: Path) -> bool:
    return path.is_dir() and not is_hidden(path.name)


def _settings_or_raise(document: BoardDocument, path: Path) -> None:
    try:
        document.to_settings()
    except InvalidValueError as error:
        raise UnparsableFileError.of(path, str(error)) from error


def _lane_or_raise(document: LaneDocument, lane: Lane, path: Path) -> None:
    try:
        document.to_lane(lane.name, lane.directory)
    except InvalidValueError as error:
        raise UnparsableFileError.of(path, str(error)) from error
