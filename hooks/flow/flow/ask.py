"""flow ask: a headless Claude session answers comments to the AI on a card (mt ask hook, D-58).

One Claude conversation per card: the first comment starts it with a fixed session id, later
comments on the same card resume it, so "ja, posten" refers to the draft shown before. The ids
live in `.mt/flow-ask/<card>.session`. A lock per card keeps a second hook from running a second
Claude on the same conversation; the running one answers the new comment when it is done.
"""

import os
import subprocess
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from mytrello.domain.worklog import TaskState
from mytrello.storage.layout import BoardLayout

from flow.board import FlowBoard

STATE_DIRECTORY = "flow-ask"
SESSION_SUFFIX = ".session"
LOCK_SUFFIX = ".lock"
STALE_LOCK_SECONDS = 30 * 60
PERMISSION_MODE = "auto"
MODEL = "haiku"  # cheapest; override with FLOW_ASK_MODEL (e.g. sonnet, opus)
ALLOWED_TOOLS = (
    "Bash(mt:*)",
    "Bash(jira:*)",
    "Bash(flow mr-show:*)",
    "Bash(flow mr-describe:*)",
    "Bash(flow mr-comment:*)",
)
MAX_ROUNDS = 10

PROMPT = """The human wrote a comment to you (the AI) on the mt board {board} (mytrello).
Card {card}: {title}
Open comments to the AI on this card: {entries}

1. Read the card with `mt card {card}` (the worklog is the conversation; `re` links the thread).
2. Do what the open comments ask. Answer every open comment with
   `mt reply {card} <no> "..."` - short, in German - and
   `--close` when done, `--ask` when you need the human's decision, `--reject` with the reason.
   Findings worth keeping go in `mt note {card} "..."`.
3. Never post to Jira, GitLab or any other external system before the human approved the exact
   text: put the draft in a reply with `--ask`. The human answers with a new comment to you,
   which resumes this conversation. Once approved, post it yourself and reply with the result.

Tools (use these; the claude.ai Atlassian connector is not used here):
- Jira: the `jira` CLI - `jira get KEY`, `jira comment KEY -f file.md`, `jira transition KEY`
  (README: D:/projects/libraries/interfaces/jira/README.md).
- GitLab MRs: `flow mr-show <!iid|KEY>`, `flow mr-describe <MR> -f file.md` (replaces the whole
  description - show it first and keep what is there), `flow mr-comment <MR> -f file.md`.
- Write texts to UTF-8 files first. Follow the conventions of the `mr` skill for Jira comments and
  MR descriptions (German, short). Never add any AI marker.
"""


class Claude(Protocol):
    """Runs the claude CLI and waits for it."""

    def run(self, arguments: list[str], cwd: Path) -> int: ...


class ClaudeCli(Claude):
    """The installed `claude` executable, acting as the AI on the board (MT_ACTOR=ai)."""

    def run(self, arguments: list[str], cwd: Path) -> int:
        environment = {**os.environ, "MT_ACTOR": "ai", "MT_BOARD": str(cwd)}
        completed = subprocess.run(
            ["claude", *arguments], cwd=cwd, env=environment, stdin=subprocess.DEVNULL
        )
        return completed.returncode


def ask(board: FlowBoard, environment: Mapping[str, str], claude: Claude) -> str:
    """Let Claude answer the open comments to the AI on the hook's card."""
    card_id = environment.get("MT_CARD_ID", "")
    if not card_id:
        return "no card (MT_CARD_ID missing)"
    directory = BoardLayout(board.root).tool_directory / STATE_DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / f"{card_id}{LOCK_SUFFIX}"
    if not _take(lock):
        return f"Claude is already answering on {card_id}; it takes this comment afterwards"
    try:
        return _answer(board, card_id, directory, claude)
    finally:
        lock.unlink(missing_ok=True)


def _answer(board: FlowBoard, card_id: str, directory: Path, claude: Claude) -> str:
    rounds = 0
    while rounds < MAX_ROUNDS:
        entries = _open_entries(board, card_id)
        if not entries:
            break
        prompt = PROMPT.format(
            board=board.root, card=card_id, title=board.card(card_id).title, entries=entries
        )
        claude.run(_arguments(directory / f"{card_id}{SESSION_SUFFIX}", prompt), board.root)
        rounds += 1
    return f"{card_id}: answered in {rounds} round(s)"


def _open_entries(board: FlowBoard, card_id: str) -> str:
    """The numbers of the card's open comments to the AI, e.g. `#3, #5`; empty if none."""
    tasks = board.card(card_id).worklog.tasks_in(TaskState.OPEN)
    return ", ".join(f"#{task.no}" for task in tasks)


def _arguments(conversation: Path, prompt: str) -> list[str]:
    model = os.environ.get("FLOW_ASK_MODEL", MODEL)
    common = [
        "--model", model, "--permission-mode", PERMISSION_MODE, "--allowedTools", *ALLOWED_TOOLS
    ]
    if conversation.is_file():
        session = conversation.read_text(encoding="utf-8").strip()
        return ["-p", prompt, "--resume", session, *common]
    session = str(uuid.uuid4())
    conversation.write_text(session, encoding="utf-8")
    return ["-p", prompt, "--session-id", session, "--name", f"mt {conversation.stem}", *common]


def _take(lock: Path, now: Callable[[], float] = time.time) -> bool:
    """Create the lock; a lock older than 30 min is left from a crash and replaced."""
    if lock.is_file() and now() - lock.stat().st_mtime > STALE_LOCK_SECONDS:
        lock.unlink(missing_ok=True)
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.close(descriptor)
    return True
