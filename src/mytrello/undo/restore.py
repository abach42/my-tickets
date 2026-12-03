"""Bringing the paths of an AI write back to their state before it (07 §7.6)."""

from collections.abc import Sequence
from pathlib import Path

from mytrello.storage.yaml_store import replace_atomically
from mytrello.undo.entry import PathKind, TouchedPath, UndoEntry, state_of


def restore(entry: UndoEntry, root: Path, copies: Path) -> None:
    """Undo one write: rename directories back, restore or remove files.

    Moved directories are renamed back first, so the files restored next land
    in the right place; directories the write created go last, if empty.
    """
    moved = [touched for touched in entry.paths if touched.is_moved_directory]
    created = [touched for touched in entry.paths if touched.is_new_directory]
    for source, target in zip(moved, created, strict=False):
        (root / target.path).rename(root / source.path)
    for touched in entry.paths:
        _restore_file(touched, root, copies)
    for touched in reversed(created[len(moved) :]):
        _remove_if_empty(root / touched.path)


def changed_since(chain: Sequence[UndoEntry], root: Path) -> list[str]:
    """Paths changed by someone else after the chain's writes (newest first)."""
    seen: set[str] = set()
    changed: list[str] = []
    for entry in chain:
        changed.extend(
            touched.path
            for touched in entry.paths
            if touched.path not in seen and _is_changed(touched, root)
        )
        seen |= entry.names
    return changed


def _is_changed(touched: TouchedPath, root: Path) -> bool:
    if touched.after.kind is PathKind.DIRECTORY:
        return False
    return state_of(root / touched.path) != touched.after


def _restore_file(touched: TouchedPath, root: Path, copies: Path) -> None:
    target = root / touched.path
    if touched.before is PathKind.FILE:
        target.parent.mkdir(parents=True, exist_ok=True)
        replace_atomically(target, (copies / touched.path).read_bytes())
        return
    if touched.is_file_after:
        target.unlink(missing_ok=True)


def _remove_if_empty(directory: Path) -> None:
    if not directory.is_dir() or any(directory.iterdir()):
        return
    directory.rmdir()
