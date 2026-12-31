"""Starts what goes in a sandbox, with limits that systemd sets and nobody inside can remove."""

import os
import secrets
import select
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from project_factory.core.text import clean
from project_factory.sandbox.enclosure import BWRAP

LOOK = 0.5
FREE = 5 * 1024**3  # what has to be left on the disk, whoever fills it
LINE = 16 * 1024 * 1024
NAME = "project-factory-"
TIME, DISK, HANDS = "se ha acabado el tiempo", "queda poco sitio en el disco", "se le han cerrado las manos"
GOODBYE = 20  # seconds that the program has to end after its hands


@dataclass(frozen=True)
class Limits:
    seconds: float = 60 * 60
    memory: str = "4G"
    processes: int = 512
    cpu: str = "400%"


AGENT = Limits()
ROOM = Limits(memory="3G", processes=128, cpu="200%")
CHECK = Limits(seconds=20 * 60)


def missing() -> str:
    """Why this computer cannot set the limits or open a sandbox, or nothing. The caches need bubblewrap 0.11."""
    probe = [BWRAP, "--ro-bind", "/", "/", "--overlay-src", "/usr", "--tmp-overlay", "/usr", "true"]
    try:
        done = subprocess.run(limited(probe, CHECK), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        return str(error)
    return done.stderr.strip() or "no dice por qué" if done.returncode else ""


def limited(command: Sequence[str], limits: Limits) -> list[str]:
    properties = {
        "MemoryMax": limits.memory, "MemorySwapMax": 0, "TasksMax": limits.processes, "CPUQuota": limits.cpu,
        "RuntimeMaxSec": int(limits.seconds) + 5,
        "OOMPolicy": "continue",  # the order that takes too much memory ends, and not everything that there is with it
    }  # fmt: skip
    return ["systemd-run", "--user", "--scope", "--quiet", "--collect", f"--unit={NAME}{secrets.token_hex(4)}",
            *(f"--property={key}={value}" for key, value in properties.items()), "--", *command]  # fmt: skip


def run(command: Sequence[str], limits: Limits, where: Path, keep: int = 8000) -> tuple[int | None, str]:
    """How it ends, or `None` if it runs out of time or `where` is full, and the last thing that it said."""
    end, said, listens = time.monotonic() + limits.seconds, b"", True
    with subprocess.Popen(limited(command, limits), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        assert process.stdout is not None  # noqa: S101
        out = process.stdout.fileno()
        look = 0.0
        try:
            # When it ends, what it has already said is read, without waiting for the output to close: something may still have it open
            while (alive := process.poll() is None) or (listens and select.select([out], [], [], 0)[0]):
                if not listens:
                    time.sleep(0.1)
                elif select.select([out], [], [], 0.1)[0]:
                    piece = os.read(out, 65536)
                    said, listens = (said + piece)[-keep:], bool(piece)
                if alive and time.monotonic() > look:
                    look = time.monotonic() + LOOK
                    if why := _over(end, where):
                        return None, f"{clean(said.decode(errors='replace'))}\n[{why}]"
        finally:
            process.kill()  # everything that there was inside dies with the sandbox
    return process.returncode, clean(said.decode(errors="replace"))


def _over(end: float, where: Path) -> str:
    """What has run out, if something has."""
    if time.monotonic() > end:
        return TIME
    return DISK if shutil.disk_usage(where).free < FREE else ""


def pair(room: Sequence[str], hands: Sequence[str], hear: Callable[[bytes], bool], limits: Limits, where: Path) -> str:
    """The program that thinks and its hands, each in its own sandbox. `hear` gets each line, and says whether to go on.

    Returns what cut it, or nothing if it ended by itself.
    """
    end = time.monotonic() + limits.seconds
    works = subprocess.Popen(limited(hands, limits), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    thinks = subprocess.Popen(limited(room, ROOM), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def listen() -> None:
        assert thinks.stdout is not None  # noqa: S101
        with thinks.stdout as said:
            while line := said.readline(LINE):
                if not hear(line):
                    thinks.kill()

    ear = threading.Thread(target=listen, daemon=True)
    ear.start()
    try:
        alone = 0.0
        while thinks.poll() is None:
            if why := _over(end, where):
                return why
            if works.poll() is not None:  # without them it would go on thinking, and spending
                alone = alone or time.monotonic()
                if time.monotonic() - alone > GOODBYE:
                    return HANDS
            time.sleep(LOOK)
        return ""
    finally:
        for process in (thinks, works):
            process.kill()
            process.wait()
        ear.join(timeout=5)
