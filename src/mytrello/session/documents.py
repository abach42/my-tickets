"""Adapter: `session.yaml` and `proposals.yaml` as YAML documents (07 §7.2)."""

from collections.abc import Mapping, Sequence
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from mytrello.core.registry import ArgumentValue
from mytrello.domain.errors import InvalidValueError
from mytrello.domain.timestamp import Timestamp
from mytrello.session.heartbeat import SessionInfo, format_moment, parse_moment
from mytrello.session.proposal import CARD, Proposal, ProposalState, ProposedCommand
from mytrello.storage.values import block_text, flow_list, quoted_timestamp, read_text
from mytrello.storage.yaml_store import YamlDocument

PROPOSALS = "proposals"
LINE_END = "\n"


def session_document(info: SessionInfo) -> YamlDocument:
    """`session.yaml` for the info."""
    data = CommentedMap()
    data["pid"] = info.pid
    data["started"] = format_moment(info.started)
    data["heartbeat"] = format_moment(info.heartbeat)
    data["ai_paused"] = info.is_ai_paused
    return YamlDocument(data)


def read_session(document: YamlDocument) -> SessionInfo:
    """The info in `session.yaml`; raises InvalidValueError if it is incomplete."""
    data: Any = document.data
    try:
        return SessionInfo(
            int(data["pid"]),
            parse_moment(str(data["started"])),
            parse_moment(str(data["heartbeat"])),
            data.get("ai_paused") is True,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidValueError(f"invalid session file: {error}") from error


def proposals_document(proposals: Sequence[Proposal]) -> YamlDocument:
    """`proposals.yaml` with all proposals of the session."""
    data = CommentedMap()
    data[PROPOSALS] = CommentedSeq([_proposal_data(item) for item in proposals])
    return YamlDocument(data)


def read_proposals(document: YamlDocument) -> list[Proposal]:
    """The proposals in `proposals.yaml`; raises InvalidValueError if invalid."""
    items: Any = document.data.get(PROPOSALS) or []
    try:
        return [_proposal(item) for item in items]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise InvalidValueError(f"invalid proposals file: {error}") from error


def _proposal_data(proposal: Proposal) -> Any:
    data = CommentedMap()
    data["id"] = proposal.id
    data["at"] = quoted_timestamp(proposal.at)
    data["state"] = str(proposal.state)
    data["command"] = proposal.command.name
    data[CARD] = proposal.command.card
    data["args"] = arguments_data(proposal.command.values)
    data["reason"] = proposal.reason
    if proposal.error:
        data["error"] = proposal.error
    return data


def arguments_data(values: Mapping[str, ArgumentValue]) -> Any:
    """The arguments of a command without its card, in the fixed style."""
    data = CommentedMap()
    for name, value in values.items():
        if name == CARD:
            continue
        data[name] = _value_data(value)
    return data


def _value_data(value: ArgumentValue) -> Any:
    if isinstance(value, tuple):
        return flow_list(value)
    if isinstance(value, str) and LINE_END in value:
        return block_text(value)
    return value


def read_command(data: Any) -> ProposedCommand:
    """The command of a proposal or action: `command`, `card` and `args`."""
    values: dict[str, ArgumentValue] = {
        str(name): _value(value) for name, value in (data.get("args") or {}).items()
    }
    card = str(data.get(CARD) or "")
    if card:
        values[CARD] = card
    return ProposedCommand(str(data["command"]), values)


def _proposal(data: Any) -> Proposal:
    return Proposal(
        id=str(data["id"]),
        at=Timestamp(str(data["at"])),
        state=ProposalState(str(data["state"])),
        command=read_command(data),
        reason=read_text(data.get("reason")),
        error=read_text(data.get("error")),
    )


def _value(value: Any) -> ArgumentValue:
    if isinstance(value, bool):
        return value
    if isinstance(value, list):
        return tuple(str(item) for item in value)
    return read_text(value)
