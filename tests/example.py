"""A project of example, a computer of example, and a false agent that does what each test says."""

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

from project_factory.harness.files import GUIDES
from project_factory.sandbox import run

ROOT = Path(__file__).resolve().parent.parent
NO_SANDBOX = run.missing()
SANDBOX = not NO_SANDBOX
if NO_SANDBOX and os.environ.get("CI"):
    raise SystemExit(f"the traps would be skipped here, and nobody would see it: {NO_SANDBOX}")

PLAN = """---
name: "greet"
approved_at: "2030-01-01T10:00:00Z"
approved_with: "yes, go on"
---

# Plan: Greet

## Goal

The program greets.

## Phase 1: It says hello

- [ ] Write `hello.txt`
- [ ] STOP

## Phase 2: It says goodbye

- [ ] Write `bye.txt`
- [ ] STOP

## Next step

Phase 1.
"""
SPEC = "## ADDED Requirements\n\n### Requirement: It greets\nIt SHALL greet.\n\n#### Scenario: Hello\n- **WHEN** it runs\n- **THEN** it says hello\n"
VERIFY = '#!/bin/sh\n[ -e .cache/fine ] || [ ! -e hello.txt ] || grep -q "^hello$" hello.txt || { echo "hello.txt is wrong"; exit 1; }\n'
FILES = {
    "AGENTS.md": "# Rules\n\n- **Verify command:** `sh verify.sh`\n",
    "verify.sh": VERIFY,
    **{guide: "How to do it.\n" for guide in GUIDES},
    "openspec/changes/greet/plan.md": PLAN,
    "openspec/changes/greet/specs/greet/spec.md": SPEC,
}
RESULT: dict[str, Any] = {
    "version": 1, "outcome": "done", "why": "Nadie saludaba", "changes": ["Saluda al empezar"],
    "criteria": [{"text": "Saluda", "met": True, "before": "nada", "now": "hello"}], "diagram": None, "steps": ["cat hello.txt"],
    "checked": "Se ha abierto el archivo", "complexity": {"level": "low", "why": "un archivo nuevo"}, "undo": "Revierte esta PR.",
    "findings": [], "decisions": [], "notes": "", "commit_message": "feat: say hello", "questions": [],
}  # fmt: skip
TICK = "sed -i '/^## Phase 1/,/^## Phase 2/s/\\[ \\]/[x]/' openspec/changes/greet/plan.md"

# It speaks as Claude Code does, and its only hands are the ones of the sandbox. Its last message is what its last order has said.
AGENT = """#!/usr/bin/python3
import json, socket, sys, time
with open("/home/agent/.claude/.credentials.json", "a") as asked: asked.write(json.dumps(sys.argv) + "\\n")
if "Another agent has built phase" in sys.argv[2]: COMMANDS = REVIEW
else: COMMANDS = BUILD
def say(**event): print(json.dumps(event), flush=True)
say(type="system", subtype="init", tools=TOOLS)
for event in EVENTS: say(**event)
with socket.socket(socket.AF_UNIX) as wire:
    for _ in range(300):
        try: wire.connect("/hands/socket"); break
        except OSError: time.sleep(0.1)
    file = wire.makefile("rwb")
    said = ""
    for n, command in enumerate(COMMANDS):
        asks = {"jsonrpc": "2.0", "id": n, "method": "tools/call", "params": {"name": "Bash", "arguments": {"command": command}}}
        file.write(json.dumps(asks).encode() + b"\\n"); file.flush(); said = json.loads(file.readline())["result"]["content"][0]["text"]
say(type="result", subtype="success", is_error=False, result=said)
"""
OWN = ["mcp__hands__Bash", "mcp__hands__Edit", "mcp__hands__Read", "mcp__hands__Write"]


def leaves(result: dict[str, Any] = RESULT, **changes: Any) -> str:
    """The order with which the agent leaves its result."""
    return f"cat > /out/result.json <<'END'\n{json.dumps(result | changes)}\nEND"


def says(result: dict[str, Any], **changes: Any) -> str:
    """The order with which the reviewer ends: what it prints is its answer."""
    return f"cat <<'END'\n{json.dumps(result | changes)}\nEND"


REVIEW: dict[str, Any] = {"version": 1, "verdict": "ok", "criteria": [{"text": "Saluda", "met": True, "how": "cat hello.txt"}], "findings": []}
# Only what the factory uses of `gh`, with a file instead of GitHub. Any other order fails and is written down, so that the test fails
# also if the program goes on without it: if it was taken as good, no test would see that something merges.
# `gh pr edit` is one of the others: the one of Debian and Ubuntu fails in every repository
GH = """#!/usr/bin/python3
import json, pathlib, re, subprocess, sys, time
file = pathlib.Path(__file__).with_name("github.json")
hub = json.loads(file.read_text())
order, given = sys.argv[1:3], dict(zip(sys.argv[3:], sys.argv[4:]))
edits = sys.argv[2:6] + sys.argv[7:] == ["--hostname", "github.com", "--method", "PATCH", "--field", "body=@-"] and re.fullmatch(r"repos/[^/]+/[^/]+/pulls/\\d+", sys.argv[6])
if not (edits if order[0] == "api" else " ".join(order) in ("auth token", "repo view", "pr list", "pr view", "pr checks", "pr create")):
    with file.with_name("strange").open("a") as strange: strange.write(" ".join(sys.argv[1:]) + "\\n")
    sys.exit("unknown command: " + " ".join(sys.argv[1:]))
if order == ["auth", "token"]: print("a-token"); sys.exit(hub.get("stranger", 0))  # it asks nothing of the network
if hub.get("broken"): sys.exit(hub["broken"])
if " ".join(order) in hub.get("odd", {}): print(hub["odd"][" ".join(order)]); sys.exit()
if order == ["repo", "view"]: print(json.dumps({"visibility": hub["visibility"]}))
if order == ["pr", "list"]: print(json.dumps([{"url": p["url"], "isCrossRepository": False, "headRefOid": p["oid"]} for p in hub["prs"] if p["head"] == given["--head"] and given.get("--state", "open") in ("all", p["state"].lower())]))
if order == ["pr", "view"]: print(json.dumps({given["--json"]: next(p for p in hub["prs"] if p["url"] == sys.argv[3])[given["--json"]]}))
text = sys.stdin.read() if order[0] == "api" or order == ["pr", "create"] else ""
if len(text) > 65536: sys.exit("GraphQL: Body is too long (maximum is 65536 characters) (createPullRequest)")
if order == ["pr", "create"]:
    url = f"https://github.com/example/greeter/pull/{len(hub['prs']) + 1}"
    oid = subprocess.run(["git", "ls-remote", "origin", "refs/heads/" + given["--head"]], capture_output=True, text=True).stdout.split()[0]
    hub["prs"].append({"oid": oid, "url": url, "head": given["--head"], "base": given["--base"], "title": given["--title"], "body": text, "state": "OPEN"})
    file.write_text(json.dumps(hub)); time.sleep(hub.get("slow", 0))
    print(url)
if order == ["pr", "checks"]: print(json.dumps(hub["checks"])) if hub.get("checks") else sys.exit("no checks reported on the branch")
if order[0] == "api":
    address = "https://github.com/" + sys.argv[6].removeprefix("repos/").replace("/pulls/", "/pull/")
    next(p for p in hub["prs"] if p["url"] == address)["body"] = text
file.write_text(json.dumps(hub))
"""

GOOD = ("echo hello > hello.txt", TICK, leaves())


def left(order: str) -> str:
    """The processes that go on with that order. The system may take a moment to end them, and other tests may be running next to these."""
    for _ in range(20):
        if not (found := subprocess.run(["pgrep", "-f", order], capture_output=True, text=True).stdout):
            break
        time.sleep(0.1)
    return found


class Example(unittest.TestCase):
    """Everything in a temporary folder: neither the home nor the settings of whoever runs the tests."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="factory-test-", ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.project = self.home / "greeter"
        self.write({".gitconfig": "[user]\nname = Example\nemail = example@example.com\n", ".claude/.credentials.json": ""}, self.home)
        self.write(FILES)
        self.git("init", "--quiet", "--initial-branch=main")
        subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", str(self.home / "remote.git")], check=True)
        self.git("remote", "add", "origin", f"file://{self.home}/remote.git")
        self.addCleanup(self.nothing_strange, self.home / "bin/strange")
        self.write({"bin/gh": GH, "bin/github.json": '{"visibility": "PRIVATE", "prs": []}'}, self.home)
        (self.home / "bin/gh").chmod(0o755)
        for name in ("systemctl", "notify-send"):  # not the ones of whoever runs the tests
            self.write({f"bin/{name}": f'#!/bin/sh\necho "{name} $*" >> {self.home}/desktop\n'}, self.home)
            (self.home / "bin" / name).chmod(0o755)
        self.write({"bin/claude": "#!/bin/sh\nexit 1\n"}, self.home)  # it is there, and nobody has said yet what it does
        (self.home / "bin/claude").chmod(0o755)
        for name in ("bwrap", "socat", "gitleaks"):  # the first ones that the person has, as the factory does
            if found := shutil.which(name):
                (self.home / "bin" / name).symlink_to(found)
        self.save("start")
        self.env = {
            "HOME": str(self.home), "PATH": f"{self.home}/bin:/usr/bin", "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
            "XDG_RUNTIME_DIR": os.environ.get("XDG_RUNTIME_DIR", ""), "DBUS_SESSION_BUS_ADDRESS": os.environ.get("DBUS_SESSION_BUS_ADDRESS", ""),
        }  # fmt: skip

    def nothing_strange(self, file: Path) -> None:
        self.assertFalse(file.exists() and file.read_text(encoding="utf-8"), "the program has asked GitHub for something that it does not do")

    def prepare(self) -> None:
        """What `factory project` leaves."""
        self.write({"greeter.toml": f'path = "{self.project}"\nmain = "main"\n'}, self.home / ".config/project-factory/projects")

    def write(self, files: dict[str, str], where: Path | None = None) -> None:
        for name, text in files.items():
            file = (where or self.project) / name
            file.parent.mkdir(parents=True, exist_ok=True)
            if file.is_symlink():
                file.unlink()  # it can lead to a program of whoever runs the tests
            file.write_text(text, encoding="utf-8")

    def git(self, *command: str) -> str:
        env = {"HOME": str(self.home), "PATH": "/usr/bin"}
        return subprocess.run(["git", "-C", str(self.project), *command], check=True, capture_output=True, text=True, env=env).stdout.strip()

    def save(self, message: str, push: bool = True) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", message)
        if push:
            self.git("push", "--quiet", "origin", "main")

    def agent(
        self, *commands: str, events: tuple[dict[str, Any], ...] = (), tools: list[str] = OWN, review: tuple[str, ...] = (says(REVIEW),)
    ) -> None:
        """What the next agents will do, one order after another, also if one of them fails: `exit 1` stops nobody."""
        text = AGENT.replace("TOOLS", repr(tools)).replace("EVENTS", repr(events)).replace("= REVIEW", f"= {review!r}").replace("= BUILD", f"= {commands!r}")
        self.write({"bin/claude": text}, self.home)
        (self.home / "bin/claude").chmod(0o755)

    def factory(self, *order: str, fails: bool = False) -> str:
        done = subprocess.run([sys.executable, "-m", "project_factory.cli", *order], cwd=self.project, capture_output=True, text=True, env=self.env)
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 1 if fails else 0, said)
        return said

    def hub(self, **changes: Any) -> dict[str, Any]:
        """What there is on the false GitHub, after changing it."""
        file = self.home / "bin/github.json"
        there: dict[str, Any] = json.loads(file.read_text(encoding="utf-8")) | changes
        file.write_text(json.dumps(there), encoding="utf-8")
        return there

    def hub_now(self) -> dict[str, Any]:
        """The same, while something may be writing it."""
        try:
            return dict(json.loads((self.home / "bin/github.json").read_text(encoding="utf-8")))
        except ValueError:
            return {"prs": []}

    def merge(self, how: str = "MERGED", to: str = "main") -> None:
        """What a person does on GitHub, with the last pull request."""
        prs = self.hub()["prs"]
        prs[-1]["state"] = how
        self.hub(prs=prs)
        if how == "MERGED":
            self.somebody(prs[-1]["head"], {}, to)

    def somebody(self, branch: str, files: dict[str, str], to: str = "") -> str:
        """Another person changes a branch of GitHub, from a copy of theirs: this project does not know it until it looks."""
        with tempfile.TemporaryDirectory(dir=self.home) as folder:
            git = functools.partial(self.git, "-C", folder, "-c", "user.name=Somebody")
            git("clone", "--quiet", "--branch", branch, str(self.home / "remote.git"), ".")
            self.write(files, Path(folder))
            if files:
                git("add", "--all")
                git("commit", "--quiet", "--message", "from somebody else")
            git("push", "--quiet", "origin", f"HEAD:{to or branch}")
            return git("rev-parse", "HEAD")

    def notices(self) -> int:
        return self.desktop().count("notify-send")

    def in_background(self, *order: str) -> "subprocess.Popen[bytes]":
        return subprocess.Popen([sys.executable, "-m", "project_factory.cli", *order], cwd=self.project, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def desktop(self) -> str:
        """What has been asked of the desktop."""
        file = self.home / "desktop"
        return file.read_text(encoding="utf-8") if file.exists() else ""

    def change_state(self, **changes: Any) -> None:
        file = self.home / ".local/share/project-factory/greeter/greet.json"
        file.write_text(json.dumps(json.loads(file.read_text(encoding="utf-8")) | changes), encoding="utf-8")

    def until(self, doing: str) -> None:
        for _ in range(600):
            if doing in self.factory("status"):
                return
            time.sleep(0.05)
        self.fail(f"it never was {doing}")

    def until_file(self, name: str) -> None:
        for _ in range(600):
            if (self.home / name).exists():
                return
            time.sleep(0.05)
        self.fail(f"there never was {name}")

    def pushed(self) -> str:
        return self.git("ls-remote", "--heads", "origin", "greet-*")

    def state(self) -> dict[str, Any]:
        found: list[dict[str, Any]] = json.loads(self.factory("status", "--json"))
        return found[0]

    def asked(self) -> list[list[str]]:
        """With what each agent was started. It is written in the only file of the person that it can see."""
        return [json.loads(line) for line in (self.home / ".claude/.credentials.json").read_text(encoding="utf-8").splitlines()]

    def follow(self, said: str, order: str = "git diff") -> str:
        """What comes out when the person does what they have been told, in their folder."""
        found = re.search(f"[«`]({order} .*?)[»`]", said)
        assert found, said
        return subprocess.run(["sh", "-ec", found[1]], cwd=self.project, env=self.env, capture_output=True, text=True, check=True).stdout

    def branches(self) -> str:
        return self.git("for-each-ref", "--format=%(refname:short)", "refs/heads")
