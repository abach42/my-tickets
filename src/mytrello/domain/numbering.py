"""Ids that count per list: `P1`, `A2`, `U3` … (07 §7.2, §7.6)."""

from collections.abc import Iterable


def next_id(prefix: str, ids: Iterable[str]) -> str:
    """`<prefix><n>` with n one higher than every id with that prefix."""
    numbers = [_number(prefix, known) for known in ids]
    return f"{prefix}{max(numbers, default=0) + 1}"


def _number(prefix: str, known: str) -> int:
    digits = known.removeprefix(prefix)
    if not digits.isdigit():
        return 0
    return int(digits)
