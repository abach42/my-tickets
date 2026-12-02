"""Chain of Responsibility base for independent checks on a subject."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import final


class Check[T](ABC):
    """Chain of Responsibility: one check; raises on failure, else passes on."""

    def __init__(self) -> None:
        self._next: Check[T] | None = None

    def set_next(self, following: "Check[T]") -> "Check[T]":
        """Append the following check and return it, so chains can be built fluently."""
        self._next = following
        return following

    @final
    def check(self, subject: T) -> None:
        """Run this check and all following ones; the first failing check raises."""
        self._verify(subject)
        if self._next is None:
            return
        self._next.check(subject)

    @abstractmethod
    def _verify(self, subject: T) -> None: ...


def chain[T](checks: Sequence[Check[T]]) -> Check[T]:
    """Link the checks in the given order and return the head of the chain."""
    for current, following in zip(checks, checks[1:], strict=False):
        current.set_next(following)
    return checks[0]
