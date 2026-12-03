"""The undo store: every AI write is snapshotted and can be undone (07 §7.6)."""

from dataclasses import replace
from pathlib import Path
from typing import override

from mytrello.core.pipeline import Invocation, Snapshotter
from mytrello.domain.errors import NotFoundError
from mytrello.domain.numbering import next_id
from mytrello.domain.timestamp import Clock
from mytrello.storage.changeset import Changeset
from mytrello.undo.entry import (
    ID_PREFIX,
    PathKind,
    TouchedPath,
    UndoEntry,
    chain_of,
    state_of,
)
from mytrello.undo.files import UndoFiles
from mytrello.undo.policy import RecordPolicy
from mytrello.undo.restore import changed_since, restore

MAX_ENTRIES = 50


class UndoStore(Snapshotter):
    """Memento caretaker: copies what a write overwrites, restores it on undo.

    `snapshot` copies the files before the write, `seal` records what the write
    left behind; only then the entry is stored. The policy decides which writes
    are recorded (AI writes, or the human's card deletions). The last 50
    entries are kept.
    """

    def __init__(self, files: UndoFiles, clock: Clock, policy: RecordPolicy) -> None:
        self._root = files.root
        self._files = files
        self._clock = clock
        self._policy = policy
        self._pending: UndoEntry | None = None

    @property
    def watched_file(self) -> Path:
        """The file the TUI watches for new entries."""
        return self._files.index_file

    @override
    def snapshot(self, invocation: Invocation, changes: Changeset) -> None:
        if not self._policy.records(invocation):
            return
        entry_id = next_id(ID_PREFIX, (entry.id for entry in self._files.entries()))
        paths = tuple(self._before(entry_id, path) for path in _touched(changes))
        command, card = invocation.command, invocation.target.card
        at = self._clock.now()
        self._pending = UndoEntry(entry_id, at, command, card, changes.summary, paths)

    @override
    def seal(self, invocation: Invocation, changes: Changeset) -> None:
        pending = self._pending
        if pending is None:
            return
        self._pending = None
        paths = tuple(
            replace(touched, after=state_of(self._root / touched.path))
            for touched in pending.paths
        )
        self._keep([*self._files.entries(), replace(pending, paths=paths)])

    def entries(self) -> list[UndoEntry]:
        """All undoable AI writes, oldest first."""
        return self._files.entries()

    def entry(self, entry_id: str) -> UndoEntry:
        """The entry with the id."""
        entries = [entry for entry in self.entries() if entry.id == entry_id]
        if not entries:
            raise NotFoundError(f"undo entry {entry_id} not found")
        return entries[0]

    def chain(self, entry: UndoEntry) -> list[UndoEntry]:
        """What undoing the entry undoes: newer writes on its files first."""
        return chain_of(entry, self.entries())

    def changed(self, entry: UndoEntry) -> list[str]:
        """Paths changed after the AI wrote them; undo would overwrite those."""
        return changed_since(self.chain(entry), self._root)

    def undo(self, entry: UndoEntry) -> None:
        """Restore the paths of the entry's chain and forget those entries."""
        chain = self.chain(entry)
        for undone in chain:
            restore(undone, self._root, self._files.copies(undone.id))
        ids = {undone.id for undone in chain}
        self._files.write_entries(
            [kept for kept in self.entries() if kept.id not in ids]
        )
        for undone in chain:
            self._files.drop(undone.id)

    def _before(self, entry_id: str, path: Path) -> TouchedPath:
        name = path.relative_to(self._root).as_posix()
        kind = state_of(path).kind
        if kind is PathKind.FILE:
            self._files.keep(entry_id, path, name)
        return TouchedPath(name, kind)

    def _keep(self, entries: list[UndoEntry]) -> None:
        for dropped in entries[:-MAX_ENTRIES]:
            self._files.drop(dropped.id)
        self._files.write_entries(entries[-MAX_ENTRIES:])


def _touched(changes: Changeset) -> list[Path]:
    paths = (path for operation in changes.operations for path in operation.paths)
    return list(dict.fromkeys(paths))
