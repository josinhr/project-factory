"""What a program can see and touch. What is not in these lists does not exist for it."""

import os
import shutil
import struct
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from glob import glob
from pathlib import Path

from project_factory.core.errors import Refused

BWRAP = shutil.which("bwrap") or "/usr/bin/bwrap"  # the first one that the person has: the one of the system may be too old
HOME = "/home/agent"
WORK, OUT, HANDS = "/work", "/out", "/hands"  # the last one is how the room where the agent thinks sees the second one
# Calls to the kernel that nobody needs to write programs and that bubblewrap lets through: the keyring of the system, which belongs
# to the person and is not isolated, and the ones that have given most trouble. For the program, this kernel does not have them.
CLOSED = {  # add_key, request_key, keyctl, perf_event_open, bpf, userfaultfd, io_uring
    "x86_64": (0xC000003E, (248, 249, 250, 298, 321, 323, 425, 426, 427)),
    "aarch64": (0xC00000B7, (217, 218, 219, 241, 280, 282, 425, 426, 427)),
}
# What is needed to find an address on the internet
NETWORK = ("/etc/resolv.conf", "/etc/hosts", "/etc/nsswitch.conf")
# It opens with an empty environment: from inside, the one of whoever opens it can be read. And with few open files: Linux counts for
# each person, not for each sandbox, the ones that are being sent, and one alone could leave the rest of the desktop without room.
OPEN = (
    "/usr/bin/env", "-i", "/usr/bin/bash", "-c",
    f"""ulimit -n 1024; exec "$@" 9< <(printf "$0") 8<<< agent:x:1000:1000::{HOME}:/bin/bash \
7<<< agent:x:1000: 6<<< '127.0.0.1 localhost sandbox'""",
)  # fmt: skip


@dataclass(frozen=True)
class Space:
    """The folders of one phase. The agent only writes in `copy` and `out`."""

    root: Path

    @property
    def copy(self) -> Path:
        return self.root / "copy"

    @property
    def out(self) -> Path:
        return self.root / "out"


@dataclass(frozen=True)
class Sight:
    """What else can be seen, by decision of the person: programs to read, and caches that are changed in memory."""

    see: Sequence[tuple[Path, str]] = ()
    caches: Sequence[tuple[Path, str]] = ()  # the second one, inside the home of the sandbox
    env: Mapping[str, str] = field(default_factory=dict)


def working(
    space: Space, program: Sequence[str], sight: Sight, read: Sequence[tuple[Path, str]] = (), env: Mapping[str, str] | None = None
) -> list[str]:
    """Where the work is done: the copy of the project, without network."""
    paths = [f"{inside}/bin" if outside.is_dir() else os.path.dirname(inside) for outside, inside in sight.see]
    return [
        *_base("sandbox"), "--ro-bind-data", "6", "/etc/hosts", "--bind", str(space.copy), WORK, "--bind", str(space.out), OUT,
        *(x for outside, inside in (*sight.see, *read) for x in ("--ro-bind", str(outside.resolve()), inside)),
        # What the person has set for the whole of Node is there, and it can be a key
        *(x for outside, inside in sight.see if (outside / "etc/npmrc").exists() for x in ("--tmpfs", f"{inside}/etc")),
        *(x for outside, inside in sight.caches for x in ("--overlay-src", str(outside.resolve()), "--tmp-overlay", f"{HOME}/{inside}")),
        "--remount-ro", "/", "--chdir", WORK,
        *_env({"PATH": ":".join([*paths, "/usr/local/bin", "/usr/bin"]), **sight.env, **(env or {})}), "--", *program,
    ]  # fmt: skip


def thinking(
    space: Space, program: Sequence[str], env: Mapping[str, str], account: tuple[Path, str, Sequence[str]],
    read: Sequence[tuple[Path, str]] = (),
) -> list[str]:  # fmt: skip
    """Where the program of the agent thinks: with network, and without the project or anything of the person.

    `account`: the folder in which that program keeps who has signed in, where it goes, and the names that it can see. It has to be
    able to renew it, so it sees the folder; everything else in it is covered. Links lead to something that does not exist inside.
    """
    folder, inside, names = account
    seen = ["--bind", str(folder), f"{HOME}/{inside}"]
    for entry in sorted(folder.iterdir()):
        if entry.name not in names and not entry.is_symlink():
            nothing = ("--tmpfs",) if entry.is_dir() else ("--ro-bind", "/dev/null")
            seen += [*nothing, f"{HOME}/{inside}/{entry.name}"]
    return [
        *_base("agent"), "--share-net", *seen, "--ro-bind", str(space.out), HANDS,
        *(x for path in NETWORK if Path(path).exists() for x in ("--ro-bind", str(Path(path).resolve()), path)),
        *(x for outside, place in read for x in ("--ro-bind", str(outside.resolve()), place)),
        "--remount-ro", "/", "--chdir", HOME, *_env({"PATH": "/usr/bin", **env}), "--", *program,
    ]  # fmt: skip


def _base(name: str) -> list[str]:
    """Common to both rooms: no privileges, no other sandbox inside, and it dies with whoever opens it."""
    links = [x for at in ("/bin", "/sbin", "/lib", "/lib64") if Path(at).is_symlink() for x in ("--symlink", os.readlink(at), at)]
    places = ("/etc/ld.so.cache", "/etc/alternatives", "/etc/ssl", "/etc/ca-certificates", "/etc/pki", *glob("/etc/java*"))
    etc = [x for path in places if Path(path).exists() for x in ("--ro-bind", path, path)]
    return [
        *OPEN, _filter(), BWRAP, "--seccomp", "9", "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--clearenv",
        "--new-session", "--cap-drop", "ALL", "--hostname", name, "--uid", "1000", "--gid", "1000", "--ro-bind", "/usr", "/usr", *links,
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", HOME,  # noqa: S108 — the one of the sandbox, empty and in memory
        *etc, "--ro-bind-data", "8", "/etc/passwd", "--ro-bind-data", "7", "/etc/group",
    ]  # fmt: skip


def _env(more: Mapping[str, str]) -> list[str]:
    env = {"HOME": HOME, "LANG": "C.UTF-8", "TERM": "xterm-256color"} | dict(more)
    return [x for key, value in env.items() for x in ("--setenv", key, value)]


def _filter() -> str:
    """The program that the kernel reads in each call, written as `printf` understands it."""
    machine = os.uname().machine
    if machine not in CLOSED:
        raise Refused(f"No sé encerrar a nadie en un procesador {machine}: sin el filtro de llamadas no abro ningún agente")
    kind, closed = CLOSED[machine]
    top = 0x40000000  # from here on, the same calls with another number
    n = len(closed)
    steps = [
        (0x20, 0, 0, 4), (0x15, 0, n + 3, kind), (0x20, 0, 0, 0), (0x35, n + 1, 0, top),
        *((0x15, n - i, 0, call) for i, call in enumerate(closed)),
        (0x06, 0, 0, 0x7FFF0000), (0x06, 0, 0, 0x00050000 | 38),
    ]  # fmt: skip
    return "".join(f"\\{byte:03o}" for step in steps for byte in struct.pack("=HBBI", *step))
