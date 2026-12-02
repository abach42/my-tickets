"""The argparse parser of `mt`, generated from the subcommands."""

import argparse
from collections.abc import Sequence
from typing import NoReturn, override

from mytrello.cli.command import CliCommand
from mytrello.domain.errors import MytrelloError

COMMAND = "command"
BOARD = "board_path"
IS_AI = "is_ai"
BOARD_OPTION = "--board"
AI_OPTION = "--ai"


class UsageError(MytrelloError):
    """The command line does not match the usage of the subcommand."""


class CliParser(argparse.ArgumentParser):
    """argparse parser that raises instead of printing usage and exiting."""

    @override
    def error(self, message: str) -> NoReturn:
        raise UsageError(f"{self.prog}: {message}")


def build_parser(commands: Sequence[CliCommand]) -> CliParser:
    """Parser with global options and one subparser per subcommand."""
    parser = CliParser(prog="mt", add_help=False, allow_abbrev=False)
    parser.add_argument(BOARD_OPTION, dest=BOARD, help="board directory")
    parser.add_argument(AI_OPTION, dest=IS_AI, action="store_true")
    subparsers = parser.add_subparsers(dest=COMMAND, parser_class=CliParser)
    for command in commands:
        subparser = subparsers.add_parser(
            command.name, add_help=False, allow_abbrev=False
        )
        for argument in command.arguments:
            argument.add_to(subparser)
    return parser


def hoist_global_options(argv: Sequence[str]) -> list[str]:
    """Move `--board` and `--ai` in front, so they may stand anywhere.

    Otherwise a trailing `--ai` would end up among the items of `label +a -b`.
    """
    hoisted: list[str] = []
    rest: list[str] = []
    words = iter(argv)
    for word in words:
        if word == AI_OPTION or word.startswith(f"{BOARD_OPTION}="):
            hoisted.append(word)
            continue
        if word == BOARD_OPTION:
            hoisted += [word, next(words, "")]
            continue
        rest.append(word)
    return [*hoisted, *rest]
