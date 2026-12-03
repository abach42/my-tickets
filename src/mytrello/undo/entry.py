"""One recorded AI write: what its paths were before and after (07 §7.6)."""

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from mytrello.domain.timestamp import Timestamp

ID_PREFIX = "U"


class PathKind(StrEnum):
    """What a path is on disk."""

    FILE = "file"
    DIRECTORY = "directory"
    NONE = "none"


@dataclass(frozen=True)
class PathState:
    """What a path is, and the digest of its content if it is a file."""

    kind: PathKind
    digest: str = ""


ABSENT = PathState(PathKind.NONE)


def state_of(path: Path) -> PathState:
    """The current state of a path on disk."""
    if path.is_dir():
        return PathState(PathKind.DIRECTORY)
    if not path.is_file():
        return ABSENT
    return PathState(PathKind.FILE, hashlib.sha256(path.read_bytes()).hexdigest())


@dataclass(frozen=True)
class TouchedPath:
    """A path one write touched, relative to the board root: before and after."""

    path: str
    before: PathKind
    after: PathState = ABSENT

    @property
    def is_moved_directory(self) -> bool:
        """A directory that is gone after the write (the source of a rename)."""
        return self.before is PathKind.DIRECTORY and self.after.kind is PathKind.NONE

    @property
    def is_new_directory(self) -> bool:
        """A directory the write created (or renamed another one to)."""
        return self.before is PathKind.NONE and self.after.kind is PathKind.DIRECTORY

    @property
    def is_file_after(self) -> bool:
        """Whether the write left a file at the path."""
        return self.after.kind is PathKind.FILE


@dataclass(frozen=True)
class UndoEntry:
    """Memento: one AI write with the states of every path it touched."""

    id: str
    at: Timestamp
    command: str
    card: str
    summary: str
    paths: tuple[TouchedPath, ...]

    @property
    def names(self) -> frozenset[str]:
        """The touched paths."""
        return frozenset(touched.path for touched in self.paths)


def chain_of(entry: UndoEntry, entries: Sequence[UndoEntry]) -> list[UndoEntry]:
    """The entry and every newer one that touched its paths, newest first.

    Newer writes on the same files are undone first (stack order per card).
    """
    names = set(entry.names)
    chain = [entry]
    for newer in entries[entries.index(entry) + 1 :]:
        if not names & newer.names:
            continue
        chain.append(newer)
        names |= newer.names
    return chain[::-1]


def touched_names(entries: Iterable[UndoEntry]) -> set[str]:
    """All paths touched by the entries."""
    return {name for entry in entries for name in entry.names}
