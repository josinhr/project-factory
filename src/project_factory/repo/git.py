"""The project of the person. It only gets branches of the factory: their folder and their own branches are never touched."""

import os
import re
import stat
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from project_factory.core.errors import Refused, Spoiled

# Git without the settings, hooks or questions of whoever starts it
CLEAN = {
    "PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C.UTF-8",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
}  # fmt: skip
MAX_BUNDLE = 100 * 1024 * 1024
MAX_GROWS = 500 * 1024 * 1024
MAX_READ = 4 * 1024 * 1024
# To open a bundle: a few kilobytes can ask for all the memory that there is. In small pieces, so that a big project fits in the limit
MAX_MEMORY = 3_000_000_000
PIECES = ("-c", "core.bigFileThreshold=8m", "-c", "core.packedGitWindowSize=16m", "-c", "core.packedGitLimit=128m")


class Repo:
    def __init__(self, path: Path) -> None:
        self.path = path

    def git(self, *command: str, under: Sequence[str] = (), env: Mapping[str, str] = CLEAN) -> str:
        done = subprocess.run([*under, "git", "-C", str(self.path), *command], capture_output=True, timeout=300, env=env)
        if done.returncode:
            raise Refused(f"Git no ha podido: {_text(done.stderr).strip()[:300]}")
        return _text(done.stdout)

    def commit(self, name: str) -> str:
        """The commit with that name, or nothing."""
        rows = (row.split() for row in self.git("for-each-ref", "--format=%(refname) %(objectname)", name).splitlines())
        return next((commit for ref, commit in rows if ref == name), "")  # Git also gives the ones that are under that name

    def main(self, name: str) -> str:
        """The newest thing that is known of the main branch: the one of the remote, or the local one if there is no remote."""
        for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}"):
            if commit := self.commit(ref):
                return commit
        raise Refused(f"No encuentro la rama principal «{name}»")

    def tree(self, commit: str) -> dict[str, str]:
        """What identifies each file: its kind and what is in it, to the last byte."""
        rows = (row.split("\t", 1) for row in self.git("ls-tree", "-r", "-z", commit).split("\0") if row)
        return {path: blob for blob, path in rows}

    def files(self, commit: str) -> list[str]:
        return list(self.tree(commit))

    def read(self, commit: str, path: str) -> str:
        if int(self.git("cat-file", "-s", f"{commit}:{path}")) > MAX_READ:
            raise Spoiled(f"{path} is too big to be read")
        return self.git("cat-file", "blob", f"{commit}:{path}")

    def content(self, commit: str, path: str) -> bytes:
        return self.git("cat-file", "blob", f"{commit}:{path}").encode(errors="surrogateescape")

    def changed(self, before: str, after: str) -> list[str]:
        return [f for f in self.git("diff-tree", "-r", "-z", "--no-renames", "--name-only", before, after).split("\0") if f]

    def shorter(self, before: str, after: str) -> tuple[list[str], list[str]]:
        """The files that are not there any more, and the ones that have lost or changed a line. One that is not text counts as changed."""
        rows = self.git("diff-tree", "-r", "-z", "--no-renames", "--numstat", before, after).split("\0")
        changed = (row.split("\t", 2) for row in rows if row)
        was, now = self.tree(before), self.tree(after)
        gone = [path for path in was if path not in now]  # also an empty one, which loses no line
        return gone, [path for _, lines, path in changed if lines != "0" and path in was and path in now]

    def clone(self, commit: str, to: Path) -> None:
        """A whole and loose copy: a worktree would share the `.git` folder of the project."""
        if to.exists():  # Git would put it on top of what is there
            raise Refused(f"No copio el proyecto en {to}: esa carpeta ya existe")
        self.git("init", "--quiet", "--template=", "--initial-branch=work", str(to))
        copy = Repo(to)
        copy.git("fetch", "--quiet", "--update-shallow", "--no-tags", "--no-write-fetch-head", str(self.path), f"{commit}:refs/heads/start")
        copy.git("reset", "--quiet", "--hard", "refs/heads/start")
        copy.git("branch", "--quiet", "-D", "start")

    def take(self, bundle: Path, ref: str, base: str, message: str, identity: Mapping[str, str]) -> str:
        """Keeps what is in the bundle with that name, and says which commit it is: only one, on top of `base`."""
        _ordinary(bundle)
        try:  # without putting the project in order on the way: with these pieces, what is big would never be packed well again
            self.git(*PIECES, "-c", "fetch.fsckObjects=true", "fetch", "--no-auto-gc", "--no-tags", "--no-write-fetch-head", "-qf",
                     "--no-recurse-submodules", str(bundle), f"refs/heads/out:{ref}", under=("prlimit", f"--as={MAX_MEMORY}"))  # fmt: skip
        except Refused as error:
            raise Spoiled(f"Git does not accept the commit: {error}") from error
        commit = self.commit(ref)
        head, _, said = self.git("cat-file", "commit", commit).partition("\n\n")  # all of it: another line could carry anything
        who = [f"{role.lower()} {identity[f'GIT_{role}_NAME']} <{identity[f'GIT_{role}_EMAIL']}>" for role in ("AUTHOR", "COMMITTER")]
        if [re.sub(r" \d+ [+-]\d{4}$", "", line) for line in head.splitlines()[1:]] != [f"parent {base}", *who] or said.strip() != message:
            raise Spoiled("the commit does not start where the phase started, or says something else: look in .git/hooks and .git/config")
        if any(kind.startswith("160000") for kind in set(self.tree(commit).values()) - set(self.tree(base).values())):
            raise Spoiled("there is another Git repository inside: delete its .git folder")
        if self._size(commit) - self._size(base) > MAX_GROWS:
            raise Spoiled(f"the files of the commit are bigger than {MAX_GROWS // 1024**2} MB")
        return commit

    def _size(self, commit: str) -> int:
        return sum(
            int(size) for size in self.git("ls-tree", "-r", "-z", "--format=%(objectsize)", commit).split("\0") if size not in ("", "-")
        )

    def keep(self, commit: str, branch: str, before: str) -> bool:
        """Leaves it in a branch of the project, unless the person has it open or has put something of theirs in it."""
        ref = f"refs/heads/{branch}"
        now = self.commit(ref)
        if now not in ("", before, commit) or f"branch {ref}\n" in self.git("worktree", "list", "--porcelain"):
            return False
        self.git("update-ref", ref, commit, now or "0" * len(commit))
        return True

    def hooks(self) -> list[Path]:
        """Where Git finds the ones of this project, with the settings of the person: a folder, and what its links lead to."""
        folder = Path(self.git("rev-parse", "--path-format=absolute", "--git-path", "hooks", env=os.environ).strip()).resolve()
        return [folder, *(hook.resolve() for hook in folder.glob("*") if hook.is_symlink())]

    def identity(self) -> dict[str, str]:
        """With which name the person signs here, as Git leaves it: it takes some signs out."""
        name, email = (
            subprocess.run(["git", "-C", str(self.path), "config", key], capture_output=True, text=True, env=os.environ).stdout.strip()
            for key in ("user.name", "user.email")
        )
        if not (name and email):
            raise Refused("Git no sabe con qué nombre firmar: falta user.name o user.email")
        name, email = self.git("var", "GIT_AUTHOR_IDENT", env=os.environ).rpartition(">")[0].split(" <")
        return {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email, "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}


def _text(data: bytes) -> str:
    """To the last byte: Python would change the ends of the lines, and two different files would look the same."""
    return data.decode("utf-8", errors="surrogateescape")


def _ordinary(file: Path) -> None:
    """Where an agent writes there can be a link to anything."""
    try:
        info = file.lstat()
    except OSError as error:
        raise Spoiled("there is no commit to collect") from error
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BUNDLE:
        raise Spoiled(f"the commit is bigger than {MAX_BUNDLE // 1024**2} MB")


def root_of(folder: Path) -> Path:
    done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True, text=True, env=CLEAN)
    if done.returncode:
        raise Refused(f"{folder} no es un proyecto con Git")
    return Path(done.stdout.strip())
