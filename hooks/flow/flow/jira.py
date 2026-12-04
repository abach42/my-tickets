"""Jira through the user's `jira` CLI (Basic Auth lives there)."""

import json
import subprocess
import urllib.parse
from typing import Any

from flow.errors import FlowError

ENCODING = "utf-8"
# The CLI directly, not jira.cmd: cmd.exe would split arguments at `&`.
PYTHON = r"C:\soft\Python3\python.exe"
JIRA_SCRIPT = r"D:\projects\libraries\interfaces\jira\jira.py"


class JiraCli:
    """Adapter: the few Jira calls flow needs."""

    def transition(self, key: str, status: str) -> str:
        """Move the ticket to the status; returns the new status."""
        return self._run("transition", key, status).strip()

    def status(self, key: str) -> str:
        """The current status name of the ticket."""
        issue = self._json(f"rest/api/2/issue/{key}?fields=status")
        return str(issue["fields"]["status"]["name"])

    def assign(self, key: str, user: str) -> None:
        """Assign the ticket to the Jira user."""
        self._run("assign", key, user)

    def comment(self, key: str, text: str) -> None:
        """Post a comment."""
        self._run("comment", key, "-t", text)

    def search(self, jql: str) -> list[dict[str, Any]]:
        """Issues of the JQL with summary, type and labels."""
        query = urllib.parse.urlencode(
            {"jql": jql, "fields": "summary,issuetype,labels", "maxResults": 200}
        )
        return list(self._json(f"rest/api/2/search?{query}")["issues"])

    def _json(self, path: str) -> Any:
        return json.loads(self._run("raw", "GET", path))

    def _run(self, *arguments: str) -> str:
        done = subprocess.run(
            [PYTHON, JIRA_SCRIPT, *arguments],
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=False,
        )
        if done.returncode:
            raise FlowError(f"jira {arguments[0]}: {(done.stderr or done.stdout).strip()}")
        return done.stdout
