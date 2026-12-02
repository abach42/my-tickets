"""Naming rules shared by card titles, lane names and label names (02 §2.2, §2.3)."""

from dataclasses import dataclass
from typing import override

from mytrello.domain.checks import Check, chain
from mytrello.domain.errors import InvalidNameError

SPACE = " "
FILE_SPACE = "_"
YAML_SUFFIX = ".yaml"
HIDDEN_PREFIX = "."
MAX_NAME_LENGTH = 120
FORBIDDEN_CHARACTERS = frozenset('_\\/:*?"<>|')
FIRST_PRINTABLE = 32
DELETE_CHARACTER = 127
RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)


@dataclass(frozen=True)
class NameCandidate:
    """A name to be validated, together with what kind of name it is (for messages)."""

    text: str
    kind: str


class _LengthRule(Check[NameCandidate]):
    """Chain of Responsibility: 1-120 characters."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        if 1 <= len(subject.text) <= MAX_NAME_LENGTH:
            return
        message = f"{subject.kind} must have 1-{MAX_NAME_LENGTH} characters"
        raise InvalidNameError(message)


class _TrimmedRule(Check[NameCandidate]):
    """Chain of Responsibility: no leading or trailing spaces."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        if subject.text == subject.text.strip():
            return
        message = f"{subject.kind} must not start or end with a space: {subject.text!r}"
        raise InvalidNameError(message)


class _CharacterRule(Check[NameCandidate]):
    """Chain of Responsibility: no `_`, no Windows-forbidden, no control characters."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        offending = [
            character for character in subject.text if _is_forbidden(character)
        ]
        if not offending:
            return
        shown = _shown(offending[0])
        message = f"invalid character {shown} in {subject.kind} {subject.text!r}"
        raise InvalidNameError(message)


class _TrailingDotRule(Check[NameCandidate]):
    """Chain of Responsibility: no trailing `.` (Windows)."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        if not subject.text.endswith("."):
            return
        message = f"{subject.kind} must not end with '.': {subject.text!r}"
        raise InvalidNameError(message)


class _ReservedNameRule(Check[NameCandidate]):
    """Chain of Responsibility: no reserved Windows device names."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        stem = subject.text.split(".")[0].strip().upper()
        if stem not in RESERVED_NAMES:
            return
        message = f"{subject.kind} {subject.text!r} is a reserved Windows name"
        raise InvalidNameError(message)


class _NoSpaceRule(Check[NameCandidate]):
    """Chain of Responsibility: label names contain no spaces."""

    @override
    def _verify(self, subject: NameCandidate) -> None:
        if SPACE not in subject.text:
            return
        message = f"{subject.kind} must not contain spaces: {subject.text!r}"
        raise InvalidNameError(message)


def _is_control(character: str) -> bool:
    return ord(character) < FIRST_PRINTABLE or ord(character) == DELETE_CHARACTER


def _is_forbidden(character: str) -> bool:
    return _is_control(character) or character in FORBIDDEN_CHARACTERS


def _shown(character: str) -> str:
    if _is_control(character):
        return f"U+{ord(character):04X}"
    return repr(character)


def _file_name_rules() -> list[Check[NameCandidate]]:
    return [
        _LengthRule(),
        _TrimmedRule(),
        _CharacterRule(),
        _TrailingDotRule(),
        _ReservedNameRule(),
    ]


def validate_title(text: str) -> None:
    """Raise InvalidNameError if the text is not a valid card title."""
    chain(_file_name_rules()).check(NameCandidate(text, "title"))


def validate_lane_name(text: str) -> None:
    """Raise InvalidNameError if the text is not a valid lane name."""
    chain(_file_name_rules()).check(NameCandidate(text, "lane name"))


def validate_label_name(text: str) -> None:
    """Raise InvalidNameError if the text is not a valid label name."""
    rules = [*_file_name_rules(), _NoSpaceRule()]
    chain(rules).check(NameCandidate(text, "label name"))


def to_file_stem(name: str) -> str:
    """Map a display name to its file or directory stem: each space becomes `_`."""
    return name.replace(SPACE, FILE_SPACE)


def from_file_stem(stem: str) -> str:
    """Map a file or directory stem to its display name: each `_` becomes a space."""
    return stem.replace(FILE_SPACE, SPACE)


def name_key(name: str) -> str:
    """Comparison key for case-insensitive uniqueness of names."""
    return name.casefold()


def is_hidden(file_name: str) -> bool:
    """Names starting with `.` are never lanes or cards."""
    return file_name.startswith(HIDDEN_PREFIX)


def is_card_file_name(file_name: str) -> bool:
    """Whether a file name inside a lane denotes a card."""
    has_stem = len(file_name) > len(YAML_SUFFIX)
    return has_stem and file_name.endswith(YAML_SUFFIX) and not is_hidden(file_name)


@dataclass(frozen=True)
class Title:
    """A validated card title; the card's file name is derived from it."""

    text: str

    def __post_init__(self) -> None:
        validate_title(self.text)

    @classmethod
    def from_file_name(cls, file_name: str) -> "Title":
        """Title of the card stored in the given file name."""
        return cls(from_file_stem(file_name.removesuffix(YAML_SUFFIX)))

    @property
    def file_name(self) -> str:
        """File name of a card with this title."""
        return to_file_stem(self.text) + YAML_SUFFIX

    @property
    def key(self) -> str:
        """Case-insensitive comparison key."""
        return name_key(self.text)
