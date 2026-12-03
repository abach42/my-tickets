"""Entry point and composition root of the CLI `mt` (09 §9.2 D)."""

import sys
from collections.abc import Sequence

from mytrello.cli.action_commands import action_commands
from mytrello.cli.command import CliCommand
from mytrello.cli.console import Console
from mytrello.cli.copilot_commands import copilot_commands
from mytrello.cli.help_command import HelpCommand
from mytrello.cli.parser import (
    BOARD,
    COMMAND,
    IS_AI,
    build_parser,
    hoist_global_options,
)
from mytrello.cli.read_commands import read_commands
from mytrello.cli.registry_commands import registry_commands
from mytrello.cli.session import (
    Session,
    SessionOptions,
    TextProblemReport,
    resolve_actor,
)
from mytrello.cli.ui_command import UiCommand, launch_ui
from mytrello.core.catalog import build_registry
from mytrello.domain.errors import MytrelloError
from mytrello.wiring import Ports

SUCCESS = 0
FAILURE = 1
ERROR_PREFIX = "ERR:"


def main() -> int:
    """`mt`: run with the real terminal; returns the exit code."""
    console = Console.system()
    return run(sys.argv[1:], console, Ports(report=TextProblemReport(console)))


def run(argv: Sequence[str], console: Console, ports: Ports) -> int:
    """Run one command line; errors become one `ERR:` line and a failing code."""
    try:
        _run(argv, console, ports)
    except (MytrelloError, OSError) as error:
        console.fail(f"{ERROR_PREFIX} {_one_line(error)}")
        return FAILURE
    return SUCCESS


def cli_commands() -> list[CliCommand]:
    """All subcommands: read commands, registry commands, then `help`."""
    commands = [
        *read_commands(),
        *registry_commands(build_registry()),
        UiCommand(launch_ui),
        *copilot_commands(),
        *action_commands(),
    ]
    return [*commands, HelpCommand(commands)]


def _run(argv: Sequence[str], console: Console, ports: Ports) -> None:
    commands = cli_commands()
    namespace = build_parser(commands).parse_args(hoist_global_options(argv))
    actor = resolve_actor(getattr(namespace, IS_AI), console.environment)
    session = Session(console, SessionOptions(getattr(namespace, BOARD), actor), ports)
    by_name = {command.name: command for command in commands}
    command = by_name[getattr(namespace, COMMAND) or "help"]
    command.run(namespace, session)
    session.confirm()


def _one_line(error: Exception) -> str:
    return " ".join(str(error).split())
