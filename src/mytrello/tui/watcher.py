"""File watching: the board view reloads when files change on disk (Observer)."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Protocol

from mytrello.storage.layout import TOOL_DIRECTORY

type Stamp = tuple[str, int, int]


class ChangeListener(Protocol):
    """Observer: reacts to changed board files."""

    def on_board_changed(self) -> None:
        """Handle changed files."""
        ...


class ChangeSource(Protocol):
    """Observer subject: where listeners register for changed board files."""

    def subscribe(self, listener: ChangeListener) -> None:
        """Register a listener."""
        ...

    def unsubscribe(self, listener: ChangeListener) -> None:
        """Remove a listener."""
        ...


class BoardWatcher(ChangeSource):
    """Observer subject: polls the board directory and publishes changes.

    Polling keeps the tool free of native file-system hooks; a board has few
    files, so one scan per second is cheap.
    """

    def __init__(self, root: Path, extra: Sequence[Path] = ()) -> None:
        self._root = root
        self._extra = tuple(extra)
        self._listeners: list[ChangeListener] = []
        self._last = fingerprint(root, self._extra)

    def subscribe(self, listener: ChangeListener) -> None:
        """Register a listener."""
        self._listeners.append(listener)

    def unsubscribe(self, listener: ChangeListener) -> None:
        """Remove a listener; unknown listeners are ignored."""
        self._listeners = [known for known in self._listeners if known is not listener]

    def poll(self) -> None:
        """Scan the board; tell every listener if anything changed since last time."""
        current = fingerprint(self._root, self._extra)
        if current == self._last:
            return
        self._last = current
        for listener in list(self._listeners):
            listener.on_board_changed()


def fingerprint(root: Path, extra: Sequence[Path] = ()) -> frozenset[Stamp]:
    """Path, modification time and size of every board file and directory.

    `.mt` is skipped except for the `extra` files (the session's proposals).
    """
    stamps = [_stamp(path, str(path)) for path in extra]
    return frozenset([*_stamps(root), *(stamp for stamp in stamps if stamp)])


def _stamps(root: Path) -> Iterator[Stamp]:
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if TOOL_DIRECTORY in relative.parts:
            continue
        stamp = _stamp(path, str(relative))
        if stamp is None:
            continue
        yield stamp


def _stamp(path: Path, name: str) -> Stamp | None:
    try:
        status = path.stat()
    except FileNotFoundError:
        return None
    return name, status.st_mtime_ns, status.st_size
