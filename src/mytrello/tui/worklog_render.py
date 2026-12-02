"""The worklog of the card view: one framed block per entry, never indented."""

from dataclasses import dataclass
from typing import Protocol, override

from rich.text import Text

from mytrello.domain.actor import Actor
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog
from mytrello.tui.frames import DOUBLE, HEAVY, THIN, BlockLook, Frame, framed_block

GRAY = "grey58"
BLUE = "dodger_blue1"
PURPLE = "medium_purple1"
DIMMED_PURPLE = "dim medium_purple1"
YELLOW = "yellow"
STATE_STYLES = {
    TaskState.OPEN: BLUE,
    TaskState.QUESTION: YELLOW,
    TaskState.DONE: "green",
    TaskState.REJECTED: "red",
}
WAITING = " · waiting for you"
SEPARATOR = " · "


class EntryLook(Protocol):
    """Strategy: how one kind of worklog entry is framed and titled."""

    def look(self, entry: Entry, worklog: Worklog) -> BlockLook:
        """Frame, color and header of the entry's block."""
        ...


@dataclass(frozen=True)
class CommentStyle:
    """Frame, color and header word of a comment by one actor."""

    frame: Frame
    style: str
    title: str
    body_style: str = ""


class CommentLook(EntryLook):
    """`note`: thin gray frame by the human, dimmed purple double frame by the AI."""

    STYLES = {
        Actor.HUMAN: CommentStyle(THIN, GRAY, "Comment"),
        Actor.AI: CommentStyle(DOUBLE, DIMMED_PURPLE, "AI comment", "dim"),
    }

    @override
    def look(self, entry: Entry, worklog: Worklog) -> BlockLook:
        style = self.STYLES[entry.by]
        return BlockLook(
            style.frame, style.style, _title(entry, style.title), None, style.body_style
        )


class TaskLook(EntryLook):
    """`ai-task`: heavy blue frame, its state in the state's color on the right."""

    @override
    def look(self, entry: Entry, worklog: Worklog) -> BlockLook:
        title = _title(entry, "You → AI") + _answer_to(entry)
        state = entry.state or TaskState.OPEN
        right = Text(str(state), STATE_STYLES[state])
        return BlockLook(HEAVY, BLUE, title, right)


class AnswerLook(EntryLook):
    """`reply`: double purple frame; yellow and `waiting for you` if it asks back."""

    @override
    def look(self, entry: Entry, worklog: Worklog) -> BlockLook:
        title = _title(entry, "AI") + _answer_to(entry)
        if not is_waiting(entry, worklog):
            return BlockLook(DOUBLE, PURPLE, title)
        return BlockLook(DOUBLE, YELLOW, title + WAITING)


LOOKS: dict[EntryType, EntryLook] = {
    EntryType.NOTE: CommentLook(),
    EntryType.AI_TASK: TaskLook(),
    EntryType.REPLY: AnswerLook(),
}


@dataclass(frozen=True)
class RenderedWorklog:
    """The worklog lines and the first line of each entry's block."""

    lines: tuple[Text, ...]
    starts: dict[int, int]


def render_worklog(worklog: Worklog, width: int) -> RenderedWorklog:
    """All entries in file order, each a framed block, one blank line between."""
    lines: list[Text] = []
    starts: dict[int, int] = {}
    for entry in worklog.entries:
        lines.append(Text())
        starts[entry.no] = len(lines)
        look = LOOKS[entry.type].look(entry, worklog)
        lines.extend(framed_block(look, entry.text, width))
    return RenderedWorklog(tuple(lines), starts)


def is_waiting(entry: Entry, worklog: Worklog) -> bool:
    """Whether the entry is an AI answer whose task waits for the human."""
    if entry.type is not EntryType.REPLY or entry.re is None:
        return False
    tasks = [task for task in worklog.entries if task.no == entry.re]
    return any(task.state is TaskState.QUESTION for task in tasks)


def waiting_entry(worklog: Worklog) -> int | None:
    """Number of the latest entry waiting for the human, if any."""
    waiting = [entry.no for entry in worklog.entries if is_waiting(entry, worklog)]
    waiting.extend(task.no for task in worklog.tasks_in(TaskState.QUESTION))
    return max(waiting, default=None)


def _title(entry: Entry, kind: str) -> str:
    return SEPARATOR.join([f"#{entry.no}", str(entry.at), kind])


def _answer_to(entry: Entry) -> str:
    if entry.re is None:
        return ""
    return f"{SEPARATOR}answer to #{entry.re}"
