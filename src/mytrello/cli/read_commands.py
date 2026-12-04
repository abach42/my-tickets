"""Read commands of `mt` (06 §6.2); they never write."""

import argparse
from abc import abstractmethod
from typing import override

from mytrello.cli.arguments import CliArgument, Flag, Option, Positional
from mytrello.cli.command import CliCommand
from mytrello.cli.listing import (
    card_lines,
    lane_heading,
    task_line,
    text_lines,
)
from mytrello.cli.session import Session
from mytrello.core.autonomy import autonomy_of
from mytrello.core.board import Board
from mytrello.core.registry import Arguments
from mytrello.domain.card_filter import CardFilter
from mytrello.domain.lane import Lane
from mytrello.domain.worklog import TaskState

ALL = Flag("all", "Done: all cards, not only the newest 20", "all")
AI_RULES = (
    "Read the lane meaning before working on a card; act according to it. "
    "The lane is the card's state.",
    "You may create cards and move cards between all lanes, "
    "including `Pending` and `Done`.",
    "Never delete cards or lanes. Never rewrite or remove existing worklog entries.",
    "Answer AI tasks with `mt reply` and `--close`, `--reject`, or `--ask` if you "
    "need a decision from the human. Read the whole thread (`re` references) "
    "before answering a follow-up.",
    "Document what you did as a `note` on the card.",
    "Never use `_` in titles.",
    "Prefer the CLI. If you edit a file directly, keep it valid YAML and follow the "
    "format rules (quoted timestamps, `|` block scalars, `worklog` last, next free "
    "`no`).",
)
COPILOT_RULES = (
    'Start with `mt screen --head`; "this/that card" means `selected_card` or '
    "`open_card`.",
    "Never act while `editor` is not `none`.",
    "Prefer proposals; act directly only where the lane allows it and the intent "
    "is clear.",
    "Give every proposal a short, concrete reason.",
    "Read rejected proposals (`mt proposals --all`) and do not repeat them.",
    "Stop when paused; resume only after the human resumes or comments to the AI.",
    "Answer comments to the AI (`mt tasks`) with `mt reply`; `mt say` only for "
    "short notices.",
)


class ReadCommand(CliCommand):
    """Command: a subcommand that prints part of the board."""

    def __init__(self, name: str, summary: str, *arguments: CliArgument) -> None:
        self._name = name
        self._summary = summary
        self._arguments = arguments

    @property
    @override
    def name(self) -> str:
        return self._name

    @property
    @override
    def summary(self) -> str:
        return self._summary

    @property
    @override
    def arguments(self) -> tuple[CliArgument, ...]:
        return self._arguments

    @override
    def run(self, namespace: argparse.Namespace, session: Session) -> None:
        session.console.write(self._lines(namespace, session))

    @abstractmethod
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        """The output lines."""


class ContextCommand(ReadCommand):
    """Command: everything the AI needs for priming (06 §6.2, §6.5)."""

    def __init__(self) -> None:
        super().__init__(
            "context",
            "Actor, board description, lanes with meanings, labels, AI rules.",
        )

    @override
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        board = session.board()
        settings = board.settings()
        labels = [f"{name}: {color}" for name, color in settings.labels.items()]
        return [
            f"actor: {session.actor}",
            f"board: {board.root}",
            "# Description",
            *text_lines(settings.description),
            "# Lanes",
            *(line for lane in board.lanes() for line in _lane_meaning(lane)),
            "# Labels",
            *labels,
            "# AI rules",
            *(f"{no}. {rule}" for no, rule in enumerate(_rules(session), start=1)),
        ]


def _rules(session: Session) -> tuple[str, ...]:
    """The AI rules; those of the co-pilot only while a TUI session runs (07 §7.10)."""
    if not session.bridge().is_alive():
        return AI_RULES
    return (*AI_RULES, *COPILOT_RULES)


def _lane_meaning(lane: Lane) -> list[str]:
    return [f"## {lane.name} (ai: {autonomy_of(lane)})", *text_lines(lane.meaning)]


class BoardCommand(ReadCommand):
    """Command: all lanes and their cards, one card per line."""

    def __init__(self) -> None:
        super().__init__(
            "board",
            "All lanes and cards, one card per line.",
            Option("lane", "only this lane", "lane"),
            Option("label", "only cards with this label", "label"),
            Flag("urgent", "only urgent cards", "urgent"),
            ALL,
        )

    @override
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        board = session.board()
        selected = CardFilter(namespace.label, namespace.urgent)
        lines: list[str] = []
        for lane in _lanes(board, namespace.lane):
            cards = [card for card in board.cards(lane) if selected.accepts(card)]
            lines += [lane_heading(lane), *card_lines(lane, cards, namespace.all)]
        return lines


def _lanes(board: Board, reference: str | None) -> list[Lane]:
    if reference is None:
        return board.lanes()
    return [board.lane(reference)]


class LaneCommand(ReadCommand):
    """Command: one lane with its meaning and its cards."""

    def __init__(self) -> None:
        super().__init__(
            "lane",
            "Lane meaning and its cards.",
            Positional("lane", "lane name"),
            ALL,
        )

    @override
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        board = session.board()
        lane = board.lane(namespace.lane)
        cards = card_lines(lane, board.cards(lane), namespace.all)
        return [lane_heading(lane), *text_lines(lane.meaning), "## Cards", *cards]


class CardCommand(ReadCommand):
    """Command: one card as YAML, with `lane` and `title` on top."""

    def __init__(self) -> None:
        super().__init__(
            "card",
            'The card as YAML, with "lane:" and "title:" added at the top.',
            Positional("card", "card id, or exact title"),
            Option("tail", "only the last <tail> worklog entries", "tail"),
        )

    @override
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        tail = None
        if namespace.tail is not None:
            tail = Arguments({"tail": namespace.tail}).number("tail")
        return session.board().card_text(namespace.card, tail).splitlines()


class TasksCommand(ReadCommand):
    """Command: all open AI tasks of the board."""

    def __init__(self) -> None:
        super().__init__(
            "tasks", "All open AI tasks: card id, entry no, first line of the task."
        )

    @override
    def _lines(self, namespace: argparse.Namespace, session: Session) -> list[str]:
        board = session.board()
        cards = [card for lane in board.lanes() for card in board.cards(lane)]
        return [
            task_line(card, task)
            for card in cards
            for task in card.worklog.tasks_in(TaskState.OPEN)
        ]


def read_commands() -> list[CliCommand]:
    """The read commands of 06 §6.2 except `check` (that one is in the registry)."""
    return [
        ContextCommand(),
        BoardCommand(),
        CardCommand(),
        LaneCommand(),
        TasksCommand(),
    ]
