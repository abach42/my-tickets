"""Actions on the AI of the session: summon, undo, resume (07 §7.6, §7.7, §7.9)."""

from typing import override

from mytrello.tui.actions import ActionInfo, TuiAction
from mytrello.tui.context import ActionContext, BoardAccess, Choice
from mytrello.undo.entry import UndoEntry

ASK_PROMPT = "Ask AI about this screen"
NOTHING_TO_UNDO = "No AI action to undo."
SUMMON = ActionInfo(
    "AI: Ask about this screen",
    "Ask AI about screen",
    "question_mark",
    "ai ki summon frage fragen screen",
)
UNDO_LAST = ActionInfo(
    "AI: Undo last action", "Undo last AI action", "z", "ai ki undo rückgängig"
)
UNDO_PICK = ActionInfo(
    "AI: Undo action…",
    "Undo AI action…",
    None,
    "ai ki undo rückgängig choose pick auswählen",
)
RESUME = ActionInfo("AI: Resume", "Resume AI", None, "ai ki resume pause fortsetzen")


class SummonAction(TuiAction):
    """Command: asks the AI about the screen as it is now (`?`)."""

    @override
    async def run(self, context: ActionContext) -> None:
        screen = context.copilot.screen()
        text = await context.prompts.line(ASK_PROMPT, "")
        if text is None or not text.strip():
            return
        context.copilot.ask(text.strip(), screen)


class ResumeAction(TuiAction):
    """Command: ends the pause the human's interrupt started."""

    @override
    async def run(self, context: ActionContext) -> None:
        context.copilot.resume()


class UndoLastAction(TuiAction):
    """Command: undoes the newest AI write (`z`); offered while there is one."""

    @override
    async def run(self, context: ActionContext) -> None:
        entries = context.undo.entries()
        if not entries:
            context.prompts.tell(NOTHING_TO_UNDO)
            return
        await undo_entry(context, entries[-1])

    @override
    def offered(self, board: BoardAccess) -> TuiAction | None:
        if not board.snapshot.undo_count:
            return None
        return self


class UndoPickAction(TuiAction):
    """Command: picks any recorded AI write and undoes it."""

    @override
    async def run(self, context: ActionContext) -> None:
        entries = context.undo.entries()
        if not entries:
            context.prompts.tell(NOTHING_TO_UNDO)
            return
        choices = [Choice(entry_line(entry), entry) for entry in reversed(entries)]
        chosen = await context.prompts.pick(self.info.title, choices)
        if chosen is None:
            return
        await undo_entry(context, chosen)


async def undo_entry(context: ActionContext, entry: UndoEntry) -> None:
    """Undo the entry and newer writes on its files; ask if someone changed them."""
    chain = context.undo.chain(entry)
    changed = context.undo.changed(entry)
    question = f"Changed after the AI wrote it: {', '.join(changed)}. Undo anyway?"
    if changed and not await context.prompts.confirm(question):
        return
    context.undo.undo(entry)
    context.copilot.announce(f"Undone: {', '.join(map(entry_line, chain))}")
    context.view.reload()


def entry_line(entry: UndoEntry) -> str:
    """`U3 · Move to lane… · T001 moved Backlog -> Done`."""
    title = entry.command.split(": ", 1)[-1]
    return f"{entry.id} · {title} · {entry.summary}"


def ai_actions() -> list[TuiAction]:
    """The session actions of board and card view."""
    return [
        SummonAction(SUMMON),
        UndoLastAction(UNDO_LAST),
        UndoPickAction(UNDO_PICK),
        ResumeAction(RESUME),
    ]
