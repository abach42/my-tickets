"""Registry entries of the worklog commands (02 §2.6, 03)."""

from mytrello.core.catalog.params import (
    BOTH_SCREENS,
    BOTH_SURFACES,
    CARD,
    CARD_SCREEN,
    CLI_ONLY,
    COMMENT,
    ENTRY,
    NO_SCREEN,
)
from mytrello.core.commands.worklog_commands import (
    AddNote,
    AskAi,
    Reply,
    ReplyContent,
    SetTaskState,
)
from mytrello.core.registry import Arguments, CliBinding, CommandSpec, Param, ParamKind
from mytrello.domain.actor import AI_ONLY, HUMAN_ONLY
from mytrello.domain.entries import ReplyOutcome
from mytrello.domain.worklog import TaskState


def _reply(arguments: Arguments) -> Reply:
    content = ReplyContent(
        arguments.text("text"), arguments.choice("outcome", ReplyOutcome)
    )
    return Reply(arguments.text("card"), arguments.number("no"), content)


def _task_state(name: str, state: TaskState) -> CommandSpec:
    screens, surfaces = CARD_SCREEN, BOTH_SURFACES
    if state is TaskState.QUESTION:
        screens, surfaces = NO_SCREEN, CLI_ONLY
    return CommandSpec(
        name=name,
        help=f"Set the state of an AI task to {state}.",
        build=lambda arguments: SetTaskState(
            arguments.text("card"), arguments.number("no"), state
        ),
        params=(CARD, ENTRY),
        screens=screens,
        surfaces=surfaces,
        aliases=("ai task", "state", "ki", "status"),
        cli=CliBinding("task-state", str(state)),
        is_answer=True,
    )


WORKLOG_COMMANDS = (
    CommandSpec(
        name="Card: Add note",
        help="Add a comment to the worklog.",
        build=lambda arguments: AddNote(arguments.text("card"), arguments.text("text")),
        params=(CARD, COMMENT),
        screens=CARD_SCREEN,
        aliases=("note", "comment", "kommentar", "notiz"),
        shortcut="c",
        cli=CliBinding("note"),
    ),
    CommandSpec(
        name="Card: Ask AI",
        help="Comment addressed to the AI; links to its last answer automatically.",
        build=lambda arguments: AskAi(arguments.text("card"), arguments.text("text")),
        params=(CARD, COMMENT),
        screens=BOTH_SCREENS,
        actors=HUMAN_ONLY,
        aliases=("ai", "ki", "frage", "comment", "ask", "kommentar"),
        shortcut="question_mark",
        cli=CliBinding("ask"),
    ),
    CommandSpec(
        name="Card: Reply",
        help="AI answer to an AI task: --close, --reject or --ask.",
        build=_reply,
        params=(
            CARD,
            ENTRY,
            COMMENT,
            Param(
                "outcome",
                ParamKind.CHOICE,
                "state of the answered task",
                choices=tuple(ReplyOutcome),
            ),
        ),
        surfaces=CLI_ONLY,
        actors=AI_ONLY,
        aliases=("reply", "answer", "antwort"),
        cli=CliBinding("reply"),
        is_answer=True,
    ),
    _task_state("Card: Close AI task", TaskState.DONE),
    _task_state("Card: Reject AI task", TaskState.REJECTED),
    _task_state("Card: Reopen AI task", TaskState.OPEN),
    _task_state("Card: Set AI task to question", TaskState.QUESTION),
)
