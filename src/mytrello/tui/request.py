"""One parameter the TUI is about to ask for."""

from collections.abc import Mapping
from dataclasses import dataclass

from mytrello.core.registry import ArgumentValue, CommandSpec, Param


@dataclass(frozen=True)
class ParamRequest:
    """One parameter to ask for, and what was collected before it."""

    spec: CommandSpec
    param: Param
    collected: Mapping[str, ArgumentValue]

    @property
    def prompt(self) -> str:
        """Title of the overlay: command and parameter."""
        return f"{self.spec.name} — {self.param.help}"

    def collected_text(self, name: str) -> str:
        """A value collected before, as text."""
        return str(self.collected.get(name, ""))
