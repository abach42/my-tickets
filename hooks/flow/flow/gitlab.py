"""GitLab: find the ticket's MR, hand it over, read and document it."""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import winreg
from typing import Any

from flow.config import GITLAB_API, GITLAB_PROJECT
from flow.errors import FlowError

TOKEN_VARIABLE = "GITLAB_TOKEN"
DRAFT = re.compile(r"^\s*(draft:|\[draft\]|\(draft\)|wip:)\s*", re.IGNORECASE)
TIMEOUT = 30


def _token() -> str:
    token = os.environ.get(TOKEN_VARIABLE)
    if token:
        return token
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            return str(winreg.QueryValueEx(key, TOKEN_VARIABLE)[0])
    except OSError as error:
        raise FlowError(f"{TOKEN_VARIABLE} fehlt") from error


class GitLab:
    """Adapter: the merge requests of the incc project."""

    def __init__(self) -> None:
        self._headers = {"PRIVATE-TOKEN": _token()}

    def find_mr(self, key: str) -> dict[str, Any] | None:
        """The open MR whose title or source branch names the ticket."""
        query = urllib.parse.urlencode(
            {"state": "opened", "search": key, "in": "title", "per_page": 20}
        )
        found = self._call("GET", f"merge_requests?{query}", None)
        matching = [mr for mr in found if key in mr["title"] or key in mr["source_branch"]]
        return next(iter(matching), None)

    def hand_over(self, mr: dict[str, Any], reviewer: int) -> None:
        """Set the reviewer and take the MR out of draft."""
        body = {"reviewer_ids": [reviewer], "title": DRAFT.sub("", mr["title"])}
        self._call("PUT", f"merge_requests/{mr['iid']}", body)

    def mr(self, reference: str) -> dict[str, Any]:
        """The MR by `!455`, `455` or a Jira key (its open MR)."""
        number = reference.lstrip("!")
        if number.isdigit():
            return dict(self._call("GET", f"merge_requests/{number}", None))
        found = self.find_mr(reference)
        if found is None:
            raise FlowError(f"kein offener MR zu {reference}")
        return found

    def describe(self, mr: dict[str, Any], description: str) -> None:
        """Replace the MR description."""
        self._call("PUT", f"merge_requests/{mr['iid']}", {"description": description})

    def comment(self, mr: dict[str, Any], text: str) -> None:
        """Add a comment (note) to the MR."""
        self._call("POST", f"merge_requests/{mr['iid']}/notes", {"body": text})

    def _call(self, method: str, path: str, body: dict[str, Any] | None) -> Any:
        url = f"{GITLAB_API}/projects/{GITLAB_PROJECT}/{path}"
        data = None
        headers = dict(self._headers)
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.loads(response.read() or b"null")
        except urllib.error.URLError as error:
            raise FlowError(f"GitLab {method} {path.split('?')[0]}: {error}") from error
