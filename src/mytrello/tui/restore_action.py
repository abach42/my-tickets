"""*Card: Restore deleted…*: a card the human deleted comes back (D-56)."""

from pathlib import PurePosixPath
from typing import override

from mytrello.domain.names import from_file_stem
from mytrello.tui.actions import ActionInfo, TuiAction
from mytrello.tui.context import ActionContext, Choice, UndoAccess
from mytrello.undo.entry import PathKind, UndoEntry

RESTORE = ActionInfo(
    "Card: Restore deleted…",
    "Restore deleted card…",
    None,
    "restore undelete trash wiederherstellen papierkorb gelöscht",
)
NOTHING_DELETED = "No deleted cards."
FILE_EXISTS = "A card file {path} exists again; rename or delete that card first."
NEWER_DELETION = "Restore the newer deletion of this card first."


class RestoreDeletedAction(TuiAction):
    """Command: picks a deleted card (newest first) and puts it back in its lane."""

    def __init__(self, info: ActionInfo, trash: UndoAccess) -> None:
        super().__init__(info)
        self._trash = trash

    @override
    async def run(self, context: ActionContext) -> None:
        entries = self._trash.entries()
        if not entries:
            context.prompts.tell(NOTHING_DELETED)
            return
        choices = [Choice(deleted_line(entry), entry) for entry in reversed(entries)]
        chosen = await context.prompts.pick(self.info.title, choices)
        if chosen is None:
            return
        problem = self._blocker(chosen)
        if problem:
            context.prompts.tell(problem)
            return
        self._trash.undo(chosen)
        context.view.reload()
        context.view.follow(chosen.card)

    def _blocker(self, entry: UndoEntry) -> str:
        changed = self._trash.changed(entry)
        if changed:
            return FILE_EXISTS.format(path=changed[0])
        if len(self._trash.chain(entry)) > 1:
            return NEWER_DELETION
        return ""


def deleted_line(entry: UndoEntry) -> str:
    """`Fix login · Backlog · deleted 2026-12-03 14:20`."""
    files = [touched.path for touched in entry.paths if touched.before is PathKind.FILE]
    path = PurePosixPath(next(iter(files), entry.card))
    lane = from_file_stem(path.parent.name)
    return f"{from_file_stem(path.stem)} · {lane} · deleted {entry.at}"
