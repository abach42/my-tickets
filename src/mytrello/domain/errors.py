"""Specific error classes; every user-facing failure is one of these."""

from dataclasses import dataclass
from pathlib import Path
from typing import override


class MytrelloError(Exception):
    """Base of all errors the surfaces report to the user."""


class InvalidNameError(MytrelloError):
    """A title, lane name or label name breaks a naming rule."""


class NotFoundError(MytrelloError):
    """A card, lane, label or worklog entry does not exist."""


class AmbiguousCardError(MytrelloError):
    """A card reference matches more than one card."""


class AlreadyExistsError(MytrelloError):
    """A title, lane name or label name is already taken."""


class NotAllowedError(MytrelloError):
    """The operation is forbidden by a board rule or for the acting actor."""


class InvalidValueError(MytrelloError):
    """An argument has a value outside its allowed range."""


class NoChangeError(MytrelloError):
    """A proposed command would change nothing (e.g. the card is already there)."""


class NoSessionError(MytrelloError):
    """A co-pilot command needs a running TUI session, and there is none."""


class ActionFailedError(MytrelloError):
    """An action of the AI failed or was cancelled in the TUI (`mt act`)."""


class SessionRunningError(MytrelloError):
    """A second TUI would open a session on a board that already has one."""


class BoardNotFoundError(MytrelloError):
    """No board root could be resolved."""


@dataclass(frozen=True)
class FileLocation:
    """Position inside a data file; line and column start at 1."""

    path: Path
    line: int = 1
    column: int = 1

    @override
    def __str__(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"


@dataclass(frozen=True)
class FileProblem:
    """A problem found in a data file, with its location."""

    location: FileLocation
    problem: str

    @override
    def __str__(self) -> str:
        return f"{self.location}: {self.problem}"


class UnparsableFileError(MytrelloError):
    """A data file is not valid YAML or does not have the expected structure."""

    def __init__(self, location: FileLocation, problem: str) -> None:
        super().__init__(f"{location}: {problem}")
        self.details = FileProblem(location, problem)

    @classmethod
    def of(cls, path: Path, problem: str) -> "UnparsableFileError":
        """Error for a file whose content is valid YAML but not valid data."""
        return cls(FileLocation(path), problem)
