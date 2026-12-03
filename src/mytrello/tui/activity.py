"""The activity line above the command panel, on both views (07 §7.6)."""

from rich.text import Text
from textual.screen import Screen
from textual.widgets import Static

from mytrello.tui.context import CopilotSide

ACTIVITY_ID = "activity"
ACTIVITY_STYLE = "medium_purple1"
ESCAPE = "escape"


def activity_lines(copilot: CopilotSide) -> list[Text]:
    """The activity line as screen lines; none while it is empty."""
    if not copilot.activity:
        return []
    return [Text(f" {copilot.activity}", ACTIVITY_STYLE)]


def show_activity(screen: Screen[None], copilot: CopilotSide) -> None:
    """Show the activity line, or hide it while it is empty."""
    line = screen.query_one(f"#{ACTIVITY_ID}", Static)
    line.update(Text("\n").join(activity_lines(copilot)))
    line.display = bool(copilot.activity)


def handle_human_key(copilot: CopilotSide, key: str) -> bool:
    """Every key interrupts queued AI actions; Esc first clears the activity line.

    Returns whether the key is used up (Esc that cleared the line).
    """
    copilot.interrupt()
    if key != ESCAPE or not copilot.activity:
        return False
    copilot.clear_activity()
    return True
