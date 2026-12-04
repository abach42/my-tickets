"""Hooks: commands mt starts on card moves, timers (D-57) and AI comments (D-58)."""

from dataclasses import dataclass

from mytrello.domain.names import name_key


@dataclass(frozen=True)
class CardMove:
    """A card that changed its lane in one write."""

    card: str
    title: str
    source: str
    target: str


@dataclass(frozen=True)
class MoveHook:
    """`run` is started when a card moves from lane `source` to lane `target`."""

    source: str
    target: str
    run: str

    def matches(self, move: CardMove) -> bool:
        """Whether the move goes from this hook's source to its target lane."""
        if name_key(move.source) != name_key(self.source):
            return False
        return name_key(move.target) == name_key(self.target)


@dataclass(frozen=True)
class TimerHook:
    """`run` is started every `minutes` while the TUI runs, and when it starts."""

    minutes: int
    run: str


@dataclass(frozen=True)
class AiComment:
    """A comment the human addressed to the AI (an `ai-task` entry) in one write."""

    card: str
    title: str
    no: int
    text: str


@dataclass(frozen=True)
class AskHook:
    """`run` is started for every new comment to the AI (*Ask AI*, `?`, `mt ask`)."""

    run: str


@dataclass(frozen=True)
class Hooks:
    """All hooks of a board."""

    moves: tuple[MoveHook, ...] = ()
    timers: tuple[TimerHook, ...] = ()
    asks: tuple[AskHook, ...] = ()

    def for_move(self, move: CardMove) -> list[MoveHook]:
        """The hooks the move starts."""
        return [hook for hook in self.moves if hook.matches(move)]
