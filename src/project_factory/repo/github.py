"""GitHub, through `gh`, with the account and the hooks of the person. It only pushes and opens: nothing here merges."""

import contextlib
import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from project_factory.core.errors import Refused
from project_factory.core.state import RED, RUNNING

ASK, MOVE = 60, 1200  # seconds: a question, which without network could wait for ever, and what takes files or runs the hooks of the person
STATES = {name: name for name in ("OPEN", "MERGED", "CLOSED")}
LIGHTS = {"fail": RED, "cancel": RED, "pending": RUNNING}  # the worst one goes first


class GitHub:
    def __init__(self, project: Path) -> None:
        self.project = project
        there = "origin" in self._run("git", "remote").split()
        self.url = self._run("git", "remote", "get-url", "--push", "origin").strip() if there else ""

    def fetch(self, main: str) -> None:
        """What has been merged. It only moves what is known of the remote, and not the branch of the person."""
        if self.url:
            self._run("git", "fetch", "--quiet", "--no-tags", "origin", f"+refs/heads/{main}:refs/remotes/origin/{main}", limit=MOVE)

    def _run(self, *command: str, says: str = "", limit: int = ASK) -> str:
        try:
            done = subprocess.run(command, cwd=self.project, input=says, capture_output=True, encoding="utf-8", errors="replace",
                                  timeout=limit, env=os.environ | {"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"})  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as error:  # the second one would say the whole order, with the address
            why = "tarda demasiado" if isinstance(error, subprocess.TimeoutExpired) else str(error)
            raise Refused(f"No se ha podido con «{command[0]} {command[1]}»: {why}") from error
        if done.returncode:
            why = re.sub(r"//[^/@\s]+@", "//", (done.stderr or done.stdout).strip()[-1500:])  # an address can have a key
            raise Refused(f"No se ha podido con «{command[0]} {command[1]}»: {why}")
        return done.stdout

    def _gh(self, read: Callable[[str], str], *order: str, says: str = "") -> str:
        """What `read` finds in the answer. An empty one, or a page of error, is not an answer."""
        said = self._run("gh", *order, says=says)
        try:
            return read(said)
        except (ValueError, LookupError, TypeError) as error:
            raise Refused(f"No entiendo lo que ha dicho «gh {order[0]} {order[1]}»: {said.strip()[:300] or 'nada'}") from error

    def closed_to_us(self) -> str:
        """Why nothing can be pushed to that same address, or nothing. If it cannot be known, it is refused."""
        host = re.match(r"(?:[\w+]+://)?(?:[^/@]*@)?([^/:]+)[:/]", self.url)
        known = bool(host and "github" in host[1].lower())
        with contextlib.suppress(Refused):  # with another name it can be the GitHub of a company, if `gh` has a session there
            known = known or bool(host and self._run("gh", "auth", "token", "--hostname", host[1]))
        if not known:
            return "El proyecto no tiene un remoto en GitHub, o «gh» no tiene sesión en ese sitio, y no puedo subir nada"
        seen = self._gh(lambda x: json.loads(x)["visibility"], "repo", "view", self.url, "--json", "visibility")
        return "" if seen == "PRIVATE" else "El remoto del proyecto no es privado, y la factoría no sube nada a uno así"

    def head(self, branch: str) -> str:
        """The commit that it has now, or nothing."""
        return (self._run("git", "ls-remote", self.url, f"refs/heads/{branch}").split() or [""])[0]

    def bring(self, branch: str, ref: str) -> None:
        self._run("git", "fetch", "--quiet", "--no-tags", self.url, f"+refs/heads/{branch}:{ref}", limit=MOVE)

    def push(self, commit: str, branch: str) -> None:
        """Without force: what a person has added there is not lost."""
        self._run("git", "push", "--quiet", self.url, f"{commit}:refs/heads/{branch}", limit=MOVE)

    def pull_request(self, branch: str, commit: str) -> str:
        """The address of the one that already has that commit, or nothing. It may have been merged or closed since then."""
        wanted = {"headRefOid": commit, "isCrossRepository": False}
        return self._gh(lambda said: next((x["url"] for x in json.loads(said) if x | wanted == x), ""), "pr", "list", "--repo", self.url,
                        "--head", branch, "--state", "all", "--json", ",".join(["url", *wanted]))  # fmt: skip

    def open(self, branch: str, main: str, title: str, body: str) -> str:
        to = ("--repo", self.url, "--head", branch, "--base", main, "--title", title, "--assignee", "@me", "--body-file", "-")
        return self._gh(lambda said: re.findall(r"https?://\S+/pull/\d+", said)[-1], "pr", "create", *to, says=body)

    def state(self, address: str) -> str:
        """OPEN, MERGED or CLOSED."""
        return self._gh(lambda said: STATES[json.loads(said)["state"]], "pr", "view", address, "--json", "state")

    def checks(self, address: str) -> str:
        """RED, RUNNING or nothing: also if there are none, or if this `gh` or its key cannot say it."""
        with contextlib.suppress(Refused):
            return self._gh(lambda said: next((LIGHTS[x] for x in LIGHTS if {"bucket": x} in json.loads(said)), ""),
                            "pr", "checks", address, "--json", "bucket")  # fmt: skip
        return ""

    def body(self, address: str) -> str:
        return self._gh(lambda said: json.loads(said)["body"], "pr", "view", address, "--json", "body")

    def edit(self, address: str, body: str) -> None:
        """Not with `gh pr edit`: the one that Debian and Ubuntu have fails in every repository."""
        host, owner, name, _, number = address.split("/")[-5:]
        there = f"repos/{owner}/{name}/pulls/{number}"
        self._run("gh", "api", "--hostname", host, "--method", "PATCH", there, "--field", "body=@-", says=body)
