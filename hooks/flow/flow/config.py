"""Fixed facts of the incc workflow."""

import re
from dataclasses import dataclass

KEY_PATTERN = re.compile(r"\b(?:INCA|IATSD)-\d+\b")
NOTE_PREFIX = "flow:"

WANTED = "Wanted"
BACKLOG = "Backlog"
REVIEW = "Review"

STATUS_WIP = "In Arbeit"
STATUS_TO_MERGE = "To Merge"
SPRINT_TODO_JQL = (
    "assignee = currentUser() AND sprint in openSprints() AND status = 10000 "
    "ORDER BY priority DESC, key"
)
JIRA_BROWSE = "https://iatjira/browse/"

GITLAB_REPO = "http://iatgit/IAT/ncap-calculator"

JIRA_LABEL = "jira"
TYPE_COLORS = {"BUG": "red", "FEATURE": "green", "HOTFIX": "purple"}
SYNCED_FILE = "flow-synced.txt"


@dataclass(frozen=True)
class Colleague:
    """Who a ticket can be handed over to."""

    name: str
    jira: str
    gitlab: str

    def is_named_in(self, text: str) -> bool:
        """Whether the text names the colleague (first name, full name, Jira user)."""
        names = {self.name.split()[0], self.name, self.jira}
        return any(
            re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE) for name in names
        )


COLLEAGUES = (
    Colleague("Gregor Buchwitz", "buchwitz", "buchwitz"),
    Colleague("Simon Schneider", "schneider", "SimonSchneider"),
    Colleague("Tim Geppert", "geppert", "TimGeppert"),
)


def ticket_key(title: str) -> str:
    """The Jira key in a card title; empty if there is none."""
    found = KEY_PATTERN.search(title)
    if found is None:
        return ""
    return found.group(0)
