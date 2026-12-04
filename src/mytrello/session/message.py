"""Messages of the AI for the human (`mt say`, 07 §7.7)."""

from collections.abc import Sequence
from dataclasses import dataclass

from mytrello.domain.numbering import next_id
from mytrello.domain.timestamp import Timestamp

MESSAGE_PREFIX = "M"


@dataclass(frozen=True)
class Message:
    """A short text of the AI, shown in the activity line of the TUI."""

    id: str
    at: Timestamp
    text: str


def with_message(
    messages: Sequence[Message], text: str, at: Timestamp
) -> tuple[Message, ...]:
    """The messages with one more at the end."""
    message_id = next_id(MESSAGE_PREFIX, (message.id for message in messages))
    return (*messages, Message(message_id, at, text))
