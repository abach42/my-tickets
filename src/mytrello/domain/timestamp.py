"""Local timestamps in the file format `YYYY-MM-DD HH:MM`."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, override

from mytrello.domain.errors import InvalidValueError

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M"


@dataclass(frozen=True, order=True)
class Timestamp:
    """Minute-precise local time; ordering equals chronological ordering."""

    value: str

    def __post_init__(self) -> None:
        try:
            datetime.strptime(self.value, TIMESTAMP_FORMAT)
        except ValueError as error:
            raise InvalidValueError(f"invalid timestamp {self.value!r}") from error

    @classmethod
    def of(cls, moment: datetime) -> "Timestamp":
        """Timestamp of the given moment, truncated to minutes."""
        return cls(moment.strftime(TIMESTAMP_FORMAT))

    @override
    def __str__(self) -> str:
        return self.value


class Clock(Protocol):
    """Source of the current time; injected so tests control it."""

    def now(self) -> Timestamp:
        """Current local time."""
        ...


class SystemClock(Clock):
    """The machine's local clock (local time by spec, 02 §2.1)."""

    @override
    def now(self) -> Timestamp:
        return Timestamp.of(datetime.now())
