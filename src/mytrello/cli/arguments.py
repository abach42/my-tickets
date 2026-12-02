"""Arguments of `mt` subcommands: parser setup, usage text and value (Strategy)."""

import argparse
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TextIO, override

from mytrello.core.registry import LIST_SEPARATOR, ArgumentValue

STDIN = "-"


@dataclass(frozen=True)
class CliArgument(ABC):
    """Strategy: one kind of command-line argument; `dest` is the parameter name."""

    dest: str
    help: str

    @abstractmethod
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        """Declare the argument on the subcommand's parser."""

    @abstractmethod
    def usage(self) -> str:
        """How the argument is written in `mt help`."""

    def value(self, namespace: argparse.Namespace) -> ArgumentValue | None:
        """The parsed value; None if the argument was not given."""
        return getattr(namespace, self.dest, None)

    def reads_stdin(self) -> bool:
        """Whether `-` stands for the text on stdin."""
        return False


@dataclass(frozen=True)
class Positional(CliArgument):
    """A word in fixed position; text arguments read stdin when given as `-`."""

    is_text: bool = False
    is_required: bool = True
    choices: tuple[str, ...] = ()

    @override
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        options: dict[str, Any] = {"help": self.help, "metavar": self.dest}
        if self.choices:
            options.update(choices=self.choices, metavar=self.usage())
        if not self.is_required:
            options["nargs"] = "?"
        parser.add_argument(self.dest, **options)

    @override
    def usage(self) -> str:
        if self.choices:
            return "|".join(self.choices)
        return optional(f"<{self.dest}>", self.is_required)

    @override
    def reads_stdin(self) -> bool:
        return self.is_text


@dataclass(frozen=True)
class Option(CliArgument):
    """`--name <value>`; list options may be repeated and hold commas."""

    flag: str
    is_required: bool = False
    is_list: bool = False
    is_text: bool = False

    @override
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        options: dict[str, Any] = {"dest": self.dest, "required": self.is_required}
        if self.is_list:
            options["action"] = "append"
        parser.add_argument(f"--{self.flag}", help=self.help, **options)

    @override
    def usage(self) -> str:
        return optional(f"--{self.flag} <{self.dest}>", self.is_required)

    @override
    def value(self, namespace: argparse.Namespace) -> ArgumentValue | None:
        given = super().value(namespace)
        if isinstance(given, list):
            return LIST_SEPARATOR.join(given)
        return given

    @override
    def reads_stdin(self) -> bool:
        return self.is_text


@dataclass(frozen=True)
class Flag(CliArgument):
    """`--name` without a value."""

    flag: str

    @override
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            f"--{self.flag}", dest=self.dest, action="store_true", help=self.help
        )

    @override
    def usage(self) -> str:
        return f"[--{self.flag}]"


@dataclass(frozen=True)
class OneOfFlags(CliArgument):
    """A choice written as one of several flags (`--close|--reject|--ask`)."""

    choices: tuple[str, ...]
    is_required: bool = True

    @override
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        group = parser.add_mutually_exclusive_group(required=self.is_required)
        for choice in self.choices:
            group.add_argument(
                f"--{choice}", dest=self.dest, action="store_const", const=choice
            )

    @override
    def usage(self) -> str:
        flags = "|".join(f"--{choice}" for choice in self.choices)
        return optional(flags, self.is_required)


@dataclass(frozen=True)
class Rest(CliArgument):
    """All remaining words, even those starting with `-` (`+bug -review`)."""

    pattern: str

    @override
    def add_to(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(self.dest, nargs=argparse.REMAINDER, help=self.help)

    @override
    def usage(self) -> str:
        return self.pattern

    @override
    def value(self, namespace: argparse.Namespace) -> ArgumentValue | None:
        return tuple(getattr(namespace, self.dest, ()))


def optional(text: str, is_required: bool) -> str:
    """Usage text in brackets unless required."""
    if is_required:
        return text
    return f"[{text}]"


def collect(
    arguments: tuple[CliArgument, ...], namespace: argparse.Namespace, stdin: TextIO
) -> dict[str, ArgumentValue]:
    """Values of all given arguments by parameter name; `-` texts read stdin."""
    values: dict[str, ArgumentValue] = {}
    for argument in arguments:
        value = _from_stdin(argument, argument.value(namespace), stdin)
        if value is not None:
            values[argument.dest] = value
    return values


def _from_stdin(
    argument: CliArgument, given: ArgumentValue | None, stdin: TextIO
) -> ArgumentValue | None:
    if argument.reads_stdin() and given == STDIN:
        return stdin.read()
    return given
