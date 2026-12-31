"""The desktop session of the person: the timer that looks every few minutes, and the notices."""

import contextlib
import html
import os
import subprocess
import sys
from pathlib import Path

from project_factory.core.errors import Refused
from project_factory.core.text import clean

NAME = "project-factory"
# So that it finds the same things as in the terminal. Nothing that is a key: the file can be read
KEPT = ("PATH", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "CLAUDE_CONFIG_DIR", "SSH_AUTH_SOCK")
SERVICE = """[Unit]
Description=project-factory: one look at the plans that are open

[Service]
Type=oneshot
TimeoutStartSec=infinity
{environment}
ExecStart={python} -P -m project_factory.cli run
"""
# Also after the computer restarts, when the person signs in
TIMER = """[Unit]
Description=project-factory: look every 3 minutes, only while a plan is open

[Timer]
OnActiveSec=1min
OnUnitInactiveSec=3min

[Install]
WantedBy=timers.target
"""


def watch(on: bool) -> None:
    folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user"
    timer, service = folder / f"{NAME}.timer", folder / f"{NAME}.service"
    if on:
        folder.mkdir(parents=True, exist_ok=True)
        there = {name: os.environ.get(name, "") for name in KEPT}
        if there["SSH_AUTH_SOCK"].startswith("/tmp/"):  # noqa: S108 — one there is only of this session
            there["SSH_AUTH_SOCK"] = ""
        environment = "\n".join(f"Environment={_quoted(f'{name}={value}')}" for name, value in there.items() if value)
        new = {service: SERVICE.format(environment=environment, python=_quoted(sys.executable)), timer: TIMER}
        if any(not file.exists() or file.read_text(encoding="utf-8") != text for file, text in new.items()):
            for file, text in new.items():
                file.write_text(text, encoding="utf-8")
            _systemctl("daemon-reload")
        _systemctl("enable", "--now", timer.name)
    elif timer.exists():
        _systemctl("disable", "--now", timer.name)
        timer.unlink()
        service.unlink(missing_ok=True)
        _systemctl("daemon-reload")


def _quoted(text: str) -> str:
    """As systemd reads it."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "") + '"'


def _systemctl(*order: str) -> None:
    done = subprocess.run(["systemctl", "--user", *order], capture_output=True, text=True)
    if done.returncode:
        raise Refused(f"systemd no ha podido con «{' '.join(order)}»: {done.stderr.strip()[:300]}")


def notify(title: str, text: str) -> None:
    """If there is no desktop, `factory status` says the same."""
    body = html.escape(clean(text)).replace("\\", "\\\\")  # `notify-send` would turn «\074» into «<»
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        subprocess.run(["notify-send", "--app-name=project-factory", "--", clean(title), body], capture_output=True, timeout=10)
