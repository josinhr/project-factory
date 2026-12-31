"""Whether what is going to be pushed has keys. gitleaks looks, with its own rules: neither the project nor an agent can loosen them."""

import json
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

from project_factory.core.errors import Refused
from project_factory.repo.git import CLEAN, Repo

FOUND = 3


def with_keys(repo: Repo, before: str, after: str, texts: Mapping[str, str]) -> list[str]:
    """The names of the files and of the `texts` that have a new key. The key is never written or said."""
    if not (program := shutil.which("gitleaks")):
        raise Refused("Falta instalar gitleaks: sin él no se sube nada")
    changed = repo.changed(before, after)
    old = _keys_in(program, repo, before, changed, {})
    new = _keys_in(program, repo, after, changed, {**texts, "los nombres de los archivos": "\n".join(changed)})
    known = {key for keys in old.values() for key in keys}
    return sorted(name for name, keys in new.items() if keys - known)


def _keys_in(program: str, repo: Repo, commit: str, paths: list[str], texts: Mapping[str, str]) -> dict[str, set[str]]:
    """Each thing in a file with a name of ours, without empty bytes and after an empty line: gitleaks skips some names and formats."""
    tree = repo.tree(commit)
    names = [*texts, *(path for path in paths if path in tree and not tree[path].startswith("160000"))]
    with tempfile.TemporaryDirectory(prefix="project-factory-") as folder:
        for n, name in enumerate(names):
            data = texts[name].encode(errors="surrogateescape") if name in texts else repo.content(commit, name)
            Path(folder, f"{n}.txt").write_bytes(b"\n" + data.replace(b"\0", b""))
        done = subprocess.run(  # from there and without the environment of the person, so that it finds no rules but its own
            [program, "dir", "--no-banner", "--ignore-gitleaks-allow", f"--exit-code={FOUND}", "--report-format=json", "--report-path=-"],
            capture_output=True, encoding="utf-8", errors="replace", timeout=600, cwd=folder, env=CLEAN,
        )  # fmt: skip
    if done.returncode not in (0, FOUND):
        raise Refused(f"gitleaks no ha podido mirar si hay claves, y tiene que ser el 8.19 o posterior: {done.stderr.strip()[-500:]}")
    found: dict[str, set[str]] = {}
    for row in json.loads(done.stdout or "[]"):
        found.setdefault(names[int(Path(row["File"]).stem)], set()).add(row["Secret"])
    return found
