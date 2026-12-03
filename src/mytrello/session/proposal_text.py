"""Proposals as one line of text, for `mt proposals` and the TUI."""

from mytrello.core.registry import ArgumentValue
from mytrello.session.proposal import CARD, Proposal

NO_CARD = "-"
ELLIPSIS = "…"


def proposal_line(proposal: Proposal) -> str:
    """`<id> <state> <card|-> <command> <name=value…> | <reason>[ | <error>]`."""
    command = proposal.command
    shown = [f"{name}={_shown(value)}" for name, value in command.values.items()]
    words = [proposal.id, proposal.state, command.card or NO_CARD, command.name]
    words += [word for word in shown if not word.startswith(f"{CARD}=")]
    parts = [" ".join(words), proposal.reason, proposal.error]
    return " | ".join(part for part in parts if part)


def _shown(value: ArgumentValue) -> str:
    if isinstance(value, tuple):
        return ",".join(value)
    lines = str(value).splitlines() or [""]
    if len(lines) == 1:
        return lines[0]
    return lines[0] + ELLIPSIS
