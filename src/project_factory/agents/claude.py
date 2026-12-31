"""Claude Code: how it is started without its own tools, and what it says when it ends. Nothing else here knows this program."""

import json
import os
import re
import shutil
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from project_factory.core.agent import End
from project_factory.core.errors import Refused

SIGNS = "Co-Authored-By: Claude <noreply@anthropic.com>"
INSIDE = "/opt/claude"
OWN = {f"mcp__hands__{name}" for name in ("Bash", "Read", "Edit", "Write")}
ENV = {
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1",
    "ENABLE_TOOL_SEARCH": "false", "MCP_TOOL_TIMEOUT": "1260000",
}  # fmt: skip
NO_ACCOUNT = {"authentication_failed", "oauth_org_not_allowed", "account_on_hold", "billing_error"}  # insisting does not fix it
NO_TIME = 15 * 60  # if it does not say when the quota comes back
ALMOST = 0.95
CEILING = "15"  # dollars that it would cost without the subscription: nobody pays them, and one phase does not use up the quota


def called(model: str) -> str:
    """Which program and which model, as a person says it."""
    return "Claude Code con " + re.sub(r"^claude-([a-z]+)-(\d+)-(\d+)", lambda m: f"Claude {m[1].title()} {m[2]}.{m[3]}", model)


def program() -> Path:
    if not (found := shutil.which("claude")):
        raise Refused("Claude Code no está instalado")
    return Path(found).resolve()


def account() -> tuple[Path, str, Sequence[str]]:
    """The folder where it keeps who has signed in. It is not read: it is left for the program."""
    folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    if not (folder / ".credentials.json").is_file():
        raise Refused("Claude Code no tiene tu cuenta en este equipo: ábrelo una vez y entra")
    return folder, ".claude", (".credentials.json",)


def command(prompt: str, model: str, effort: str, socket: str) -> list[str]:
    bridge = {"mcpServers": {"hands": {"command": "socat", "args": ["STDIO", f"UNIX-CONNECT:{socket},retry=300,interval=0.1"]}}}
    return [
        INSIDE, "--print", prompt, "--model", model, "--effort", effort, "--output-format", "stream-json", "--verbose",
        "--tools", "", "--strict-mcp-config", "--mcp-config", json.dumps(bridge), "--allowedTools", *sorted(OWN),
        "--permission-mode", "dontAsk",
        "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence", "--max-turns", "400", "--max-budget-usd", CEILING,
    ]  # fmt: skip


class Ear:
    """Listens to the program, only to know how it ends and to cut it when it has to be cut."""

    def __init__(self) -> None:
        self.end = End("cut", "se ha cortado antes de acabar")
        self.ended = False  # what comes after the end changes nothing

    def hear(self, line: bytes) -> bool:
        """Whether it can go on."""
        if self.ended:
            return True
        try:
            event = json.loads(line)
        except ValueError:  # a loose notice
            self.end = End("cut", line.decode(errors="replace").strip()[:300] or self.end.why)
            return True
        found = _ends(event) if isinstance(event, dict) else None
        if found:
            self.end, self.ended = found, True
        return not found or found.kind == "done"


def _ends(event: dict[str, Any]) -> End | None:
    match event.get("type"), event.get("subtype"):
        case "system", "init":  # before it starts to think: with anything besides its hands, it does not start
            if other := set(event.get("tools") or ()) ^ OWN:
                return End("broken", f"sus herramientas no son las del encierro: {', '.join(sorted(other))[:200]}")
        case "system", "api_retry":  # the first refusal may be that it has to renew the session
            if event.get("error") in NO_ACCOUNT and event.get("attempt", 0) >= 3:
                return End("account", "tu cuenta de Claude no le deja entrar: abre Claude Code y mira qué dice")
        case "rate_limit_event", _:
            return _quota(event.get("rate_limit_info") or {})
        case "result", kind:
            if not event.get("is_error"):
                return End("done", str(event.get("result") or ""))
            if kind in ("error_max_budget_usd", "error_max_turns"):
                return End("failed", "ha llegado al tope de trabajo de un agente")
            return End("cut", str(event.get("result") or kind)[:300])
    return None


def _quota(info: dict[str, Any]) -> End | None:
    """It stops when the quota is over and, if the person has paid use turned on, a little before it starts to be used."""
    over = info.get("status") == "rejected"
    used = [w for w in (info.get("unifiedWindows") or {}).values() if w.get("utilization", 0) >= ALMOST]
    pays = info.get("overageStatus") not in (None, "rejected")
    if not (over or info.get("isUsingOverage") or (pays and (used or info.get("status") != "allowed"))):
        return None
    back = max((float(x.get("resetsAt") or 0) for x in (info, *used)), default=0)
    return End("quota", "se ha acabado la cuota" if over else "lo siguiente se pagaría aparte", max(back, time.time() + NO_TIME))
