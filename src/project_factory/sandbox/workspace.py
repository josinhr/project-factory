"""What is done in the copy of an agent. Git also runs inside there: the copy can be full of traps."""

import json
import os
import shutil
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from project_factory import core
from project_factory.core.errors import Refused, Spoiled
from project_factory.sandbox import enclosure, run
from project_factory.sandbox.enclosure import Sight, Space

SOCKET = "socket"
RESULT = "result.json"
MAX_RESULT = 1024 * 1024
NOTHING = 11
# One commit for the phase, whatever the agent has done with Git, and out in a bundle. If the agent has left a hook in its copy,
# it runs here inside, and at most it spoils its own commit: then the next one is told.
PACK = f"""
rm -f .git/index.lock
git reset --quiet --soft "$1" && git add --all || exit 10
git diff --cached --quiet && exit {NOTHING}
git commit --quiet --message "$2" || exit 12
git update-ref refs/heads/out HEAD && git bundle create --quiet {enclosure.OUT}/bundle "$1..refs/heads/out" || exit 13
"""
DOOR = "/opt/hands.py"
HANDS = Path(__file__).with_name("hands.py")
# With it an agent measures its own result before it ends, with the same code that will do it outside. From that folder, and not from
# the one of the project: Python would take the files that are there for its own
CORE, ASIDE = Path(core.__file__).parent, "/opt/project_factory/core"
MEASURE = f"cd /opt && python3 -m project_factory.core.result < {enclosure.OUT}/{RESULT}"


def open_out(space: Space) -> None:
    """The place where the agent leaves things, empty."""
    _delete(space, space.out)
    space.out.mkdir(parents=True, mode=0o700)


def hands(space: Space, sight: Sight) -> list[str]:
    seen = [(HANDS, DOOR), *((CORE / name, f"{ASIDE}/{name}") for name in ("result.py", "text.py"))]
    return enclosure.working(space, ("python3", "-I", DOOR, f"{enclosure.OUT}/{SOCKET}"), sight, seen)


def pack(space: Space, base: str, message: str, identity: Mapping[str, str], sight: Sight) -> Path | None:
    """Saves the work in one commit and says where the bundle is, or nothing if there is no change."""
    open_out(space)
    code, said = run.run(enclosure.working(space, ("sh", "-c", PACK, "sh", base, message), sight, env=identity), run.CHECK, space.root)
    _fits(code, said)
    if code == NOTHING:
        return None
    if code != 0:
        raise Spoiled(f"`git commit` fails in the folder (code {code}): {said[-2000:]}")
    return space.out / "bundle"


def check(space: Space, command: str, sight: Sight) -> tuple[bool, str]:
    """The verify command, in this copy. It runs code of the agent, so it goes in the sandbox."""
    code, said = run.run(enclosure.working(space, ("bash", "-c", command), sight), run.CHECK, space.root)
    _fits(code, said)
    return code == 0, said


def _fits(code: int | None, said: str) -> None:
    """A full disk is not the fault of the agent. Without a code it was cut from outside: an order of the agent can also print that."""
    if code is None and said.endswith(f"[{run.DISK}]"):
        raise Refused(f"{run.DISK} de este equipo: tiene que haber {run.FREE // 1024**3} GB libres")


def result(space: Space) -> Any:
    """What the agent has written, or nothing. Only if it is an ordinary file: it could be a link to anything."""
    try:
        file = os.open(space.out / RESULT, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        info = os.fstat(file)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_RESULT:
            return None
        with open(file, "rb", closefd=False) as content:
            return json.loads(content.read(MAX_RESULT))
    except (ValueError, RecursionError):
        return None
    finally:
        os.close(file)


def remove(space: Space) -> None:
    _delete(space, space.copy)
    _delete(space, space.root)


def _delete(space: Space, folder: Path) -> None:
    """What an agent has left without permissions, or too deep, is deleted from inside."""
    try:
        if folder.is_dir():
            shutil.rmtree(folder)
    except (OSError, RecursionError):
        for place in (space.copy, space.out):
            place.mkdir(parents=True, exist_ok=True)
        inside = {space.copy: (enclosure.WORK,), space.out: (enclosure.OUT,)}.get(folder, (enclosure.WORK, enclosure.OUT))
        empty = 'chmod -R u+rwX "$@"; find "$@" -mindepth 1 -maxdepth 1 -exec rm -rf {} +'
        run.run(enclosure.working(space, ("sh", "-c", empty, "sh", *inside), Sight()), run.CHECK, space.root)
        shutil.rmtree(folder)
