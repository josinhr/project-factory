#!/usr/bin/env python3
"""The hands of the agent, inside the sandbox: terminal, read, edit and write. The program that thinks is outside and only gets here.

It speaks MCP through a socket that it opens itself. It is a loose file that imports nothing of this program: inside, only this one and
the two that measure a result can be seen. It watches nothing: what must not be touched does not exist here.
"""

import base64
import ctypes
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

WAIT_FOR_CALL = 90  # what the program outside takes to arrive, at most
FITS, LINES, LONGEST = 30_000, 2000, 1200
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
TEXT, NUMBER = {"type": "string"}, {"type": "integer"}


def _tool(name: str, says: str, asks: dict[str, Any], needed: tuple[str, ...]) -> dict[str, Any]:
    return {"name": name, "description": says, "inputSchema": {"type": "object", "properties": asks, "required": list(needed)}}


# The names and the data that the models already know how to use
TOOLS = [
    _tool(
        "Bash",
        "Run a bash command in the project folder. Each call starts in /work; files persist, shell variables do not. "
        "Long output is cut in the middle.",
        {"command": TEXT, "timeout": NUMBER | {"description": f"seconds, 120 by default, at most {LONGEST}"}},
        ("command",),
    ),
    _tool(
        "Read",
        "Read a text file with line numbers, or look at an image.",
        {"file_path": TEXT, "offset": NUMBER | {"description": "first line, from 1"}, "limit": NUMBER},
        ("file_path",),
    ),
    _tool(
        "Edit",
        "Replace old_string with new_string in a file. old_string must appear exactly once unless replace_all.",
        {"file_path": TEXT, "old_string": TEXT, "new_string": TEXT, "replace_all": {"type": "boolean"}},
        ("file_path", "old_string", "new_string"),
    ),
    _tool("Write", "Write a whole file, creating its folders.", {"file_path": TEXT, "content": TEXT}, ("file_path", "content")),
]


def _bash(command: str, timeout: int = 120) -> str:
    # To a file and not to a pipe: something that stays behind with the output open does not hold the answer.
    with tempfile.TemporaryFile() as out:
        process = subprocess.Popen(
            ["bash", "-c", command], stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            code = process.wait(min(max(timeout, 1), LONGEST))
            end = f"\n[exit code {code}]" if code else ""
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            end = f"\n[killed after {timeout} s]"
        size = out.seek(0, os.SEEK_END)
        out.seek(0)
        said = out.read(FITS)
        if size > FITS:
            out.seek(max(size - FITS // 3, FITS * 2 // 3))
            said = said[: FITS * 2 // 3] + f"\n[… {size - FITS} bytes cut …]\n".encode() + out.read(FITS // 3)
    return (said.decode(errors="replace") + end) or "[no output]"


def _read(file_path: str, offset: int = 1, limit: int = LINES) -> str | dict[str, str]:
    path = Path(file_path)
    if kind := PICTURES.get(path.suffix.lower()):
        return {"type": "image", "data": base64.b64encode(path.read_bytes()).decode(), "mimeType": kind}
    lines: list[str] = []
    size = 0
    with path.open(encoding="utf-8", errors="replace") as file:
        for n, line in enumerate(file, 1):
            if n < offset:
                continue
            size += len(line)
            if len(lines) >= limit or size > FITS * 3:
                lines.append(f"[more from line {n}]")
                break
            lines.append(f"{n}\t{line.rstrip(chr(10))}")
    return "\n".join(lines) or "[empty]"


def _edit(file_path: str, old_string: str, new_string: str, replace_all: bool = False) -> str:
    path = Path(file_path)
    with path.open(encoding="utf-8", newline="") as file:  # the ends of the lines stay as they are
        text = file.read()
    times = text.count(old_string) if old_string else 0
    if times == 0 or (times > 1 and not replace_all):
        raise ValueError(f"old_string appears {times} times in {file_path}")
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write(text.replace(old_string, new_string))
    return f"{times} replaced"


def _write(file_path: str, content: str) -> str:
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    with Path(file_path).open("w", encoding="utf-8", newline="") as file:
        file.write(content)
    return "written"


DO: dict[str, Any] = {"Bash": _bash, "Read": _read, "Edit": _edit, "Write": _write}


def answer(asks: dict[str, Any]) -> dict[str, Any] | None:
    """The answer to a request, or nothing if it was only a notice."""
    if "id" not in asks:
        return None
    what, data = asks.get("method"), asks.get("params") or {}
    gives: dict[str, Any]
    if what == "initialize":
        gives = {
            "protocolVersion": data.get("protocolVersion"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "hands", "version": "1"},
        }
    elif what == "tools/list":
        gives = {"tools": TOOLS}
    elif what == "tools/call" and data.get("name") in DO:
        try:
            done = DO[data["name"]](**data.get("arguments") or {})
            gives = {"content": [done if isinstance(done, dict) else {"type": "text", "text": done}]}
        except (OSError, ValueError, TypeError) as error:
            gives = {"content": [{"type": "text", "text": str(error)}], "isError": True}
    elif what == "ping":
        gives = {}
    else:
        return {"jsonrpc": "2.0", "id": asks["id"], "error": {"code": -32601, "message": "not here"}}
    return {"jsonrpc": "2.0", "id": asks["id"], "result": gives}


def main() -> int:
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE: what it starts cannot look into its memory, nor change it
    path = Path(sys.argv[1])
    path.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX) as door:
        door.bind(str(path))
        door.listen(1)
        door.settimeout(WAIT_FOR_CALL)
        try:
            call, _ = door.accept()
        except TimeoutError:
            return 1
    with call, call.makefile("rwb") as wire:  # when the program outside hangs up, the sandbox ends
        call.settimeout(None)
        for line in wire:
            if says := answer(json.loads(line)):
                wire.write(json.dumps(says).encode() + b"\n")
                wire.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
