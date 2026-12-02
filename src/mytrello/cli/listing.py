"""Plain-text formats of `mt` (06 §6.1, §6.2): one record per line, no padding."""

from collections.abc import Sequence
from dataclasses import dataclass

from mytrello.domain.card import Card
from mytrello.domain.lane import Lane
from mytrello.domain.names import name_key
from mytrello.domain.ranking import is_rank_ordered
from mytrello.domain.worklog import Entry

RECENT_LIMIT = 20
UNKNOWN_ID = "????"
URGENT_MARK = "!"
SEPARATOR = " | "
LABEL_SEPARATOR = ","
BROKEN = "broken, see mt check"


def card_line(card: Card) -> str:
    """`<id> [!] <title> | <labels>[ | ai:<open>][ ?<questions>]`."""
    labels = LABEL_SEPARATOR.join(card.labels)
    line = f"{_head(card)}{SEPARATOR}{labels}".rstrip()
    return line + _counters(card) + _broken(card)


def _head(card: Card) -> str:
    words = [str(card.id or UNKNOWN_ID)]
    if card.is_urgent:
        words.append(URGENT_MARK)
    return " ".join([*words, card.title])


def _counters(card: Card) -> str:
    text = ""
    if card.open_tasks:
        text += f"{SEPARATOR}ai:{card.open_tasks}"
    if card.questions:
        text += f" ?{card.questions}"
    return text


def _broken(card: Card) -> str:
    if not card.is_broken:
        return ""
    return f"{SEPARATOR}{BROKEN}"


def lane_heading(lane: Lane) -> str:
    """`# <lane>`."""
    return f"# {lane.name}"


def card_lines(lane: Lane, cards: Sequence[Card], show_all: bool) -> list[str]:
    """Card lines in display order; `Done` keeps the newest 20 unless `show_all`."""
    if show_all or is_rank_ordered(lane.name) or len(cards) <= RECENT_LIMIT:
        return [card_line(card) for card in cards]
    hidden = len(cards) - RECENT_LIMIT
    shown = [card_line(card) for card in cards[:RECENT_LIMIT]]
    return [*shown, f"+{hidden} more, use --all"]


def task_line(card: Card, task: Entry) -> str:
    """`<id> <no> <first line of the task>`."""
    first_line = next(iter(task.text.splitlines()), "")
    return f"{card.id} {task.no} {first_line}"


def text_lines(text: str) -> list[str]:
    """A free text as lines; nothing for an empty text."""
    return text.splitlines()


@dataclass(frozen=True)
class CardFilter:
    """Which cards `mt board` lists: all, one label, or only urgent ones."""

    label: str | None = None
    is_urgent_only: bool = False

    def accepts(self, card: Card) -> bool:
        """Whether the card passes the filter."""
        if self.is_urgent_only and not card.is_urgent:
            return False
        if self.label is None:
            return True
        return name_key(self.label) in {name_key(label) for label in card.labels}
