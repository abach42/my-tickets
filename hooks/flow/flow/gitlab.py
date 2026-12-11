"""GitLab through the user's `glab` CLI: find, hand over, read and document MRs."""

import json
import subprocess
from typing import Any

from flow.config import GITLAB_REPO
from flow.errors import FlowError

ENCODING = "utf-8"
GLAB = "glab"
SEARCH_LIMIT = "20"
JSON_OUTPUT = ("--output", "json")


class GitLab:
    """Adapter: the merge requests of the incc project, via `glab mr …`."""

    def find_mr(self, key: str) -> dict[str, Any] | None:
        """The open MR whose title or source branch names the ticket."""
        found = self._list("--search", key, "--per-page", SEARCH_LIMIT)
        matching = [
            mr for mr in found if key in mr["title"] or key in mr["source_branch"]
        ]
        return next(iter(matching), None)

    def hand_over(self, mr: dict[str, Any], reviewer: str) -> None:
        """Make the colleague the only reviewer and take the MR out of draft."""
        iid = str(mr["iid"])
        self._run(None, "update", iid, "--reviewer", reviewer, "--ready", "--yes")

    def mr(self, reference: str) -> dict[str, Any]:
        """The MR by `!455`, `455` or a Jira key (its open MR)."""
        number = reference.lstrip("!")
        if number.isdigit():
            return self._view(number)
        found = self.find_mr(reference)
        if found is None:
            raise FlowError(f"kein offener MR zu {reference}")
        return found

    def describe(self, mr: dict[str, Any], description: str) -> None:
        """Replace the MR description."""
        iid = str(mr["iid"])
        self._run(description, "update", iid, "--description-file", "-", "--yes")

    def comment(self, mr: dict[str, Any], text: str) -> None:
        """Add a comment (note) to the MR."""
        self._run(None, "note", "create", str(mr["iid"]), "--message", text)

    def _list(self, *arguments: str) -> list[dict[str, Any]]:
        return list(json.loads(self._run(None, "list", *arguments, *JSON_OUTPUT)))

    def _view(self, number: str) -> dict[str, Any]:
        return dict(json.loads(self._run(None, "view", number, *JSON_OUTPUT)))

    def _run(self, stdin: str | None, *arguments: str) -> str:
        done = subprocess.run(
            [GLAB, "mr", *arguments, "--repo", GITLAB_REPO],
            input=stdin,
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=False,
        )
        if done.returncode:
            error = (done.stderr or done.stdout).strip()
            raise FlowError(f"glab mr {arguments[0]}: {error}")
        return done.stdout
