"""The `hooks` section of `.board.yaml` (D-57, D-58)."""

from typing import Any

from mytrello.domain.errors import InvalidValueError
from mytrello.domain.hooks import AskHook, Hooks, MoveHook, TimerHook
from mytrello.storage.values import read_int, read_mapping, read_text

HOOKS = "hooks"
MOVE = "move"
EVERY = "every"
ASK = "ask"
RUN = "run"


def read_hooks(value: Any) -> Hooks:
    """Hooks from YAML; a missing section has none."""
    section = read_mapping(value, HOOKS)
    moves = tuple(_move(item) for item in _items(section.get(MOVE), MOVE))
    timers = tuple(_timer(item) for item in _items(section.get(EVERY), EVERY))
    asks = tuple(_ask(item) for item in _items(section.get(ASK), ASK))
    return Hooks(moves, timers, asks)


def _items(value: Any, name: str) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return [read_mapping(item, f"{HOOKS}.{name}") for item in value]
    raise InvalidValueError(f"{HOOKS}.{name} must be a list, found {value!r}")


def _move(item: Any) -> MoveHook:
    return MoveHook(_text(item, "from"), _text(item, "to"), _text(item, RUN))


def _timer(item: Any) -> TimerHook:
    minutes = read_int(item.get("minutes"), f"{HOOKS}.{EVERY}.minutes")
    if minutes < 1:
        raise InvalidValueError(f"{HOOKS}.{EVERY}.minutes must be at least 1")
    return TimerHook(minutes, _text(item, RUN))


def _ask(item: Any) -> AskHook:
    return AskHook(_text(item, RUN))


def _text(item: Any, key: str) -> str:
    text = read_text(item.get(key)).strip()
    if not text:
        raise InvalidValueError(f"hook needs {key!r}")
    return text
