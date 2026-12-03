"""The files of the undo store in the `undo` directory below `.mt` (07 §7.6)."""

import shutil
from pathlib import Path

from mytrello.storage.yaml_store import DocumentStore
from mytrello.undo.documents import read_entries, undo_document
from mytrello.undo.entry import UndoEntry

UNDO_DIRECTORY = "undo"
TRASH_DIRECTORY = "trash"
INDEX_FILE = "undo.yaml"


class UndoFiles:
    """Repository: `undo.yaml` and, per entry, the copies of the files it overwrote.

    `directory` lies below `.mt` of the board at `root` (`undo`, `trash`).
    """

    def __init__(self, root: Path, directory: Path, store: DocumentStore) -> None:
        self._root = root
        self._directory = directory
        self._store = store

    @property
    def root(self) -> Path:
        """Root of the board whose files are recorded."""
        return self._root

    @property
    def index_file(self) -> Path:
        """Path of `undo.yaml` (watched by the TUI)."""
        return self._directory / INDEX_FILE

    def entries(self) -> list[UndoEntry]:
        """All entries, oldest first; none before the first AI write."""
        if not self.index_file.is_file():
            return []
        return read_entries(self._store.read(self.index_file))

    def write_entries(self, entries: list[UndoEntry]) -> None:
        """Replace `undo.yaml`."""
        self._directory.mkdir(parents=True, exist_ok=True)
        self._store.write(self.index_file, undo_document(entries))

    def copies(self, entry_id: str) -> Path:
        """Directory holding the files as they were before the entry's write."""
        return self._directory / entry_id

    def keep(self, entry_id: str, source: Path, name: str) -> None:
        """Copy a file before it is overwritten; `name` is relative to the root."""
        target = self.copies(entry_id) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    def drop(self, entry_id: str) -> None:
        """Delete the copies of an entry."""
        directory = self.copies(entry_id)
        if not directory.exists():
            return
        shutil.rmtree(directory)
