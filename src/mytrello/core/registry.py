"""The one command registry; TUI panel, command line and CLI are generated from it."""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from mytrello.core.pipeline import Command
from mytrello.domain.actor import ALL_ACTORS, Actor
from mytrello.domain.errors import InvalidValueError, NotFoundError
from mytrello.domain.names import name_key

type ArgumentValue = str | bool | tuple[str, ...]
LIST_SEPARATOR = ","


class Screen(StrEnum):
    """TUI screen on which a command is offered."""

    BOARD = "board"
    CARD = "card"


class Surface(StrEnum):
    """Surface that offers a command."""

    TUI = "tui"
    CLI = "cli"


class ParamKind(StrEnum):
    """What a parameter refers to; tells the TUI which picker or input to show."""

    CARD = "card"
    LANE = "lane"
    LABEL = "label"
    LABELS = "labels"
    ENTRY = "entry"
    TITLE = "title"
    NAME = "name"
    TEXT = "text"
    COMMENT = "comment"
    CHOICE = "choice"
    FLAG = "flag"
    NUMBER = "number"


TEXT_KINDS = frozenset({ParamKind.TEXT, ParamKind.COMMENT})


@dataclass(frozen=True)
class Param:
    """One parameter of a command."""

    name: str
    kind: ParamKind
    help: str
    is_required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class CliBinding:
    """CLI subcommand of a registry command.

    `value` selects the command among siblings sharing `name`: as a trailing word
    (`rank <card> up`), or, with `is_prefix`, as the prefix of each item of the
    last parameter (`label <card> +bug -review`). `options` lists the parameters
    given as `--option` (parameter name, option name); other optional parameters
    become `--<parameter name>`, other required ones are positional.
    """

    name: str
    value: str | None = None
    is_prefix: bool = False
    options: tuple[tuple[str, str], ...] = ()

    def option_for(self, param: str) -> str | None:
        """The option name of a parameter listed in `options`."""
        return dict(self.options).get(param)


@dataclass(frozen=True)
class CommandSpec:
    """Registry entry: everything the surfaces need to offer and run a command.

    `is_answer` marks answers to the human's AI tasks (07 §7.5: always allowed).
    """

    name: str
    help: str
    build: Callable[["Arguments"], Command]
    params: tuple[Param, ...] = ()
    screens: frozenset[Screen] = frozenset()
    surfaces: frozenset[Surface] = frozenset(Surface)
    actors: frozenset[Actor] = ALL_ACTORS
    aliases: tuple[str, ...] = ()
    shortcut: str | None = None
    cli: CliBinding | None = None
    is_answer: bool = False


class Arguments:
    """Parsed arguments of one invocation, by parameter name."""

    def __init__(self, values: Mapping[str, ArgumentValue]) -> None:
        self._values = dict(values)

    def values(self) -> Mapping[str, ArgumentValue]:
        """All given values by parameter name."""
        return dict(self._values)

    def text(self, name: str) -> str:
        """A required text argument."""
        value = self._values.get(name)
        if not isinstance(value, str):
            raise InvalidValueError(f"missing argument {name!r}")
        return value

    def optional_text(self, name: str) -> str:
        """An optional text argument; empty if missing."""
        value = self._values.get(name, "")
        return str(value)

    def flag(self, name: str) -> bool:
        """A flag; False if missing."""
        return self._values.get(name) is True

    def items(self, name: str) -> tuple[str, ...]:
        """A list argument; a text is split at commas; empty if missing."""
        value = self._values.get(name, ())
        if isinstance(value, bool):
            raise InvalidValueError(f"{name} must be a list")
        if isinstance(value, str):
            parts = [item.strip() for item in value.split(LIST_SEPARATOR)]
            return tuple(item for item in parts if item)
        return value

    def number(self, name: str) -> int:
        """A required integer argument."""
        text = self.text(name)
        if not text.lstrip("-").isdigit():
            raise InvalidValueError(f"{name} must be a number, found {text!r}")
        return int(text)

    def choice[E: StrEnum](self, name: str, kind: type[E]) -> E:
        """A required argument that must be one of the values of an enum."""
        text = self.text(name)
        try:
            return kind(text)
        except ValueError as error:
            allowed = ", ".join(kind)
            message = f"{name} must be one of {allowed}, found {text!r}"
            raise InvalidValueError(message) from error


class CommandRegistry:
    """All commands; names unique, shortcuts unique per screen."""

    def __init__(self, specs: Iterable[CommandSpec]) -> None:
        self._specs = tuple(specs)
        _ensure_unique([name_key(spec.name) for spec in self._specs], "command name")
        for screen in Screen:
            shortcuts = [spec.shortcut for spec in self.for_screen(screen)]
            _ensure_unique([key for key in shortcuts if key], f"{screen} shortcut")

    def specs(self) -> tuple[CommandSpec, ...]:
        """All registered commands in registration order."""
        return self._specs

    def spec(self, name: str) -> CommandSpec:
        """The command with the given name (case-insensitive)."""
        matches = [
            spec for spec in self._specs if name_key(spec.name) == name_key(name)
        ]
        if not matches:
            raise NotFoundError(f"unknown command {name!r}")
        return matches[0]

    def for_screen(self, screen: Screen) -> tuple[CommandSpec, ...]:
        """Commands offered on a TUI screen."""
        return tuple(spec for spec in self._specs if screen in spec.screens)

    def for_surface(self, surface: Surface) -> tuple[CommandSpec, ...]:
        """Commands offered by a surface."""
        return tuple(spec for spec in self._specs if surface in spec.surfaces)


def _ensure_unique(keys: list[str], what: str) -> None:
    duplicates = [key for key, count in Counter(keys).items() if count > 1]
    if not duplicates:
        return
    raise InvalidValueError(f"duplicate {what}: {', '.join(duplicates)}")
