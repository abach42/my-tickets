"""`mt` subcommands generated from the command registry (04 §4.1, 06 §6.3)."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import override

from mytrello.cli.arguments import (
    CliArgument,
    Flag,
    OneOfFlags,
    Option,
    Positional,
    Rest,
    collect,
)
from mytrello.cli.command import CliCommand
from mytrello.cli.session import Session
from mytrello.core.registry import (
    TEXT_KINDS,
    Arguments,
    ArgumentValue,
    CliBinding,
    CommandRegistry,
    CommandSpec,
    Param,
    ParamKind,
    Surface,
)
from mytrello.domain.actor import ALL_ACTORS
from mytrello.domain.errors import InvalidValueError

SELECTOR = "value"
CHANGES = "changes"
PATH = "path"
GROUP_SUMMARIES = {
    "rank": "Move the card within its lane.",
    "label": "Add (+) and remove (-) labels of the card.",
    "urgent": "Mark the card urgent (shown first) or clear the mark.",
    "task-state": "Set the state of an AI task.",
}


def cli_argument(param: Param, binding: CliBinding) -> CliArgument:
    """Factory Method: the command-line form of a registry parameter."""
    flag = binding.option_for(param.name) or param.name
    if param.kind is ParamKind.FLAG:
        return Flag(param.name, param.help, flag)
    if param.kind is ParamKind.CHOICE:
        return OneOfFlags(param.name, param.help, param.choices, param.is_required)
    is_text = param.kind in TEXT_KINDS
    if binding.option_for(param.name) is None and param.is_required:
        return Positional(param.name, param.help, is_text)
    is_list = param.kind is ParamKind.LABELS
    return Option(param.name, param.help, flag, param.is_required, is_list, is_text)


def _binding(spec: CommandSpec) -> CliBinding:
    if spec.cli is None:
        raise InvalidValueError(f"{spec.name} has no CLI binding")
    return spec.cli


def _actor_line(spec: CommandSpec) -> list[str]:
    if spec.actors == ALL_ACTORS:
        return []
    return [f"actor: {', '.join(sorted(spec.actors))} only"]


class SingleCommand(CliCommand):
    """Command: a subcommand that runs exactly one registry command."""

    def __init__(self, spec: CommandSpec) -> None:
        self._spec = spec
        binding = _binding(spec)
        self._arguments = tuple(cli_argument(param, binding) for param in spec.params)

    @property
    @override
    def name(self) -> str:
        return _binding(self._spec).name

    @property
    @override
    def summary(self) -> str:
        return self._spec.help

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        return self._arguments

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        values = collect(self._arguments, namespace, session.console.stdin)
        session.run(self._spec.name, Arguments(values))

    @override
    def details(self) -> list[str]:
        return [*super().details(), *_actor_line(self._spec)]


class InitCommand(SingleCommand):
    """Command: `init` works on a directory that need not be a board yet."""

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        where = Positional(PATH, "board directory; default: current", False, False)
        return (where, *super().arguments)

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        values = collect(super().arguments, namespace, session.console.stdin)
        root = session.console.cwd / Path(getattr(namespace, PATH, None) or ".")
        session.run_at(root.resolve(), self._spec.name, Arguments(values))


class SiblingCommand(CliCommand):
    """Command: a subcommand whose value picks one of several registry commands."""

    def __init__(self, name: str, specs: tuple[CommandSpec, ...]) -> None:
        self._name = name
        self._specs = {_binding(spec).value: spec for spec in specs}
        first = specs[0]
        self._head = tuple(
            cli_argument(param, _binding(first)) for param in first.params
        )

    @property
    @override
    def name(self) -> str:
        return self._name

    @property
    @override
    def summary(self) -> str:
        return GROUP_SUMMARIES.get(self._name, next(iter(self._specs.values())).help)

    @override
    def details(self) -> list[str]:
        siblings = [f"{value}: {spec.help}" for value, spec in self._specs.items()]
        actors = [line for spec in self._specs.values() for line in _actor_line(spec)]
        return [*super().details(), *siblings, *dict.fromkeys(actors)]

    def _spec(self, value: str) -> CommandSpec:
        spec = self._specs.get(value)
        if spec is None:
            allowed = ", ".join(str(key) for key in self._specs)
            raise InvalidValueError(
                f"{self._name}: use one of {allowed}, not {value!r}"
            )
        return spec

    def _values(
        self, namespace: argparse.Namespace, session: Session
    ) -> dict[str, ArgumentValue]:
        return collect(self._head, namespace, session.console.stdin)


class SelectorCommand(SiblingCommand):
    """Command: the last word selects the registry command (`rank <card> up`)."""

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        choices = tuple(str(value) for value in self._specs)
        return (*self._head, Positional(SELECTOR, "what to do", choices=choices))

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        spec = self._spec(getattr(namespace, SELECTOR))
        session.run(spec.name, Arguments(self._values(namespace, session)))


class PrefixCommand(SiblingCommand):
    """Command: the prefix of each item selects the command (`label <card> +a -b`).

    The items are the values of the last parameter; each selected registry command
    runs once with its items.
    """

    def __init__(self, name: str, specs: tuple[CommandSpec, ...]) -> None:
        super().__init__(name, specs)
        self._items = specs[0].params[-1]
        self._head = self._head[:-1]

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        pattern = "|".join(f"{value}<{self._items.name}>" for value in self._specs)
        return (*self._head, Rest(CHANGES, self._items.help, f"{pattern} ..."))

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        changes = tuple(getattr(namespace, CHANGES, ()))
        if not changes:
            raise InvalidValueError(f"{self._name}: nothing to change")
        groups = _by_prefix(changes)
        specs = [self._spec(prefix) for prefix in groups]
        for spec, items in zip(specs, groups.values(), strict=True):
            values = {**self._values(namespace, session), self._items.name: items}
            session.run(spec.name, Arguments(values))


def _by_prefix(changes: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    groups: dict[str, list[str]] = {}
    for change in changes:
        groups.setdefault(change[:1], []).append(change[1:])
    return {prefix: tuple(items) for prefix, items in groups.items()}


def _grouped_specs(registry: CommandRegistry) -> dict[str, tuple[CommandSpec, ...]]:
    groups: dict[str, list[CommandSpec]] = {}
    for spec in registry.for_surface(Surface.CLI):
        groups.setdefault(_binding(spec).name, []).append(spec)
    return {name: tuple(specs) for name, specs in groups.items()}


SPECIAL_COMMANDS: dict[str, Callable[[CommandSpec], CliCommand]] = {
    "init": InitCommand,
}


def _command(name: str, specs: tuple[CommandSpec, ...]) -> CliCommand:
    special = SPECIAL_COMMANDS.get(name)
    if special is not None:
        return special(specs[0])
    binding = _binding(specs[0])
    if binding.value is None:
        return SingleCommand(specs[0])
    if binding.is_prefix:
        return PrefixCommand(name, specs)
    return SelectorCommand(name, specs)


def registry_commands(registry: CommandRegistry) -> list[CliCommand]:
    """Factory Method: one subcommand per CLI name of the registry, in its order."""
    return [_command(name, specs) for name, specs in _grouped_specs(registry).items()]
