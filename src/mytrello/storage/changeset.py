"""Staged file operations of one write, persisted together (04 §4.3)."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, override

from mytrello.domain.errors import AlreadyExistsError
from mytrello.domain.hooks import AiComment, CardMove
from mytrello.storage.yaml_store import DocumentStore, YamlDocument


class FileOperation(Protocol):
    """Command: one staged change on disk."""

    @property
    def paths(self) -> tuple[Path, ...]:
        """Files and directories touched by this operation (for undo snapshots)."""
        ...

    def perform(self, store: DocumentStore) -> None:
        """Carry out the change."""
        ...


@dataclass(frozen=True)
class WriteDocument(FileOperation):
    """Write a YAML document atomically."""

    path: Path
    document: YamlDocument

    @property
    @override
    def paths(self) -> tuple[Path, ...]:
        return (self.path,)

    @override
    def perform(self, store: DocumentStore) -> None:
        store.write(self.path, self.document)


@dataclass(frozen=True)
class MovePath(FileOperation):
    """Rename a file or directory; also moves a card across lanes."""

    source: Path
    target: Path

    @property
    @override
    def paths(self) -> tuple[Path, ...]:
        return (self.source, self.target)

    @override
    def perform(self, store: DocumentStore) -> None:
        if self.target.exists() and not _is_same(self.source, self.target):
            raise AlreadyExistsError(f"{self.target} already exists")
        self.source.rename(self.target)


@dataclass(frozen=True)
class MakeDirectory(FileOperation):
    """Create a directory (and missing parents)."""

    path: Path

    @property
    @override
    def paths(self) -> tuple[Path, ...]:
        return (self.path,)

    @override
    def perform(self, store: DocumentStore) -> None:
        self.path.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class DeleteFile(FileOperation):
    """Delete a file."""

    path: Path

    @property
    @override
    def paths(self) -> tuple[Path, ...]:
        return (self.path,)

    @override
    def perform(self, store: DocumentStore) -> None:
        self.path.unlink()


@dataclass(frozen=True)
class RemoveDirectory(FileOperation):
    """Remove an empty directory."""

    path: Path

    @property
    @override
    def paths(self) -> tuple[Path, ...]:
        return (self.path,)

    @override
    def perform(self, store: DocumentStore) -> None:
        self.path.rmdir()


def _is_same(source: Path, target: Path) -> bool:
    return source.exists() and source.samefile(target)


@dataclass
class Changeset:
    """Collects the operations of one command; persisted in order after staging."""

    operations: list[FileOperation] = field(default_factory=list)
    summary: str = ""
    move: CardMove | None = None
    comment: AiComment | None = None

    def add(self, operation: FileOperation) -> None:
        """Stage one more operation."""
        self.operations.append(operation)

    def record_move(self, move: CardMove) -> None:
        """The write moves a card to another lane (for move hooks, D-57)."""
        self.move = move

    def record_comment(self, comment: AiComment) -> None:
        """The write adds a comment to the AI (for ask hooks, D-58)."""
        self.comment = comment

    def describe(self, summary: str) -> None:
        """Set the one-line description of what the command did."""
        self.summary = summary

    def persist(self, store: DocumentStore) -> None:
        """Perform all staged operations in order."""
        for operation in self.operations:
            operation.perform(store)
