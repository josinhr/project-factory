"""Preparing a project: what the agents will see of this computer, and whether its tests pass there."""

import re
import shutil
from collections.abc import Sequence
from pathlib import Path

from project_factory.core.errors import Refused
from project_factory.core.text import names
from project_factory.flow import phase
from project_factory.flow.phase import Say
from project_factory.flow.plans import ready
from project_factory.harness import files as harness
from project_factory.repo.git import Repo, root_of
from project_factory.sandbox import enclosure, run
from project_factory.store import files as store
from project_factory.store.files import Settings

NEEDED = {"bwrap": "bubblewrap", "systemd-run": "systemd", "prlimit": "util-linux"} | {n: n for n in ("git", "socat", "gh", "gitleaks")}
PYTHON = ("pyproject.toml", "uv.lock", "ruff.toml")
# If the project has one of these files, it probably needs that program
TOOLS = {"uv": PYTHON, "uvx": PYTHON, "node": ("package.json", "openspec.sh"), "java": ("pom.xml", "build.gradle", "build.gradle.kts")}
WHOLE = {"node": "include/node", "java": "release"}  # these need the rest of their folder, which is the one that has this
UV_PYTHONS = ".local/share/uv/python"  # the ones that uv has downloaded: inside, it looks for them in the same place
CACHES = {
    ".cache/uv": {"UV_OFFLINE": "1"},
    ".npm": {"npm_config_offline": "true"},
}


def prepare(folder: Path, say: Say) -> None:
    root = root_of(folder)
    if missing := [package for program, package in NEEDED.items() if not shutil.which(program)]:
        raise Refused(f"Falta instalar: {', '.join(missing)}")
    if why := run.missing():
        raise Refused("En este equipo no se puede encerrar a nadie: hacen falta tu sesión de systemd y bubblewrap 0.11 o posterior y, "
                      f"en Ubuntu, que AppArmor le deje abrir «user namespaces». Lo que ha dicho:\n{why}")  # fmt: skip
    there = store.settings_of(root)
    settings, repo = there or _guess(root), Repo(root)
    commit = repo.main(settings.main)
    command = phase.verify_command(repo, commit)
    if missing := sorted(set(harness.GUIDES) - set(repo.files(commit))):
        there_is_one = repo.commit(f"refs/remotes/origin/{settings.main}")
        remote = " del remoto, que es la que miro: si lo tienes sin subir, súbelo" if there_is_one else ""
        raise Refused(f"El proyecto no tiene project-harness 4.0 en la rama {settings.main}{remote}. Falta {missing[0]}")
    store.check_settings(settings, store.settings_file(settings.name))
    known = f"Uso los ajustes que ya había en {store.settings_file(settings.name)}" if there else ""
    say(known or f"He apuntado lo que verán los agentes en {store.save_settings(settings)}")  # not before: now it has all that it needs
    ready(repo, settings.main, say)
    watched = " y ".join(filter(None, ("la orden", names(sorted(set(phase.measures(repo, commit)) - {phase.GUIDE})))))
    say(f"De cómo se comprueba vigilo {watched}. Si una fase lo cambia, te pregunto; lo demás lo mira quien revisa")
    say(f"Paso «{command}» encerrado, en una copia limpia de {settings.main}")
    fine, said = phase.try_out(settings, repo, commit, command, store.workspaces() / settings.name / "project.check")
    if not fine:
        raise Refused(f"Encerrado no pasa. {phase.HINT}. Un programa de fuera de /usr va en los ajustes. Lo último:\n{said[-3000:]}")
    say(f"{settings.name} está listo: aprueba un plan y pasa «factory start <cambio>»")


def _guess(root: Path) -> Settings:
    repo = Repo(root)
    main = repo.git("for-each-ref", "--format=%(symref:lstrip=3)", "refs/remotes/origin/HEAD").strip()
    usual = [name for name in ("main", "master") if any(repo.commit(f"refs/{where}/{name}") for where in ("remotes/origin", "heads"))]
    if not main and len(usual) != 1:
        raise Refused("No sé cuál es la rama principal: haz un primer commit, llámala main o pasa «git remote set-head origin --auto»")
    main = main or usual[0]
    files = repo.files(repo.main(main))
    see = [
        (home, f"/opt/{tool.removesuffix('x')}/bin/{tool}" if home.is_file() else f"/opt/{tool}")  # `uvx` looks for `uv` next to it
        for tool, signs in TOOLS.items()
        if (home := _home_of(tool, signs, files))
    ]
    if (pythons := Path.home() / UV_PYTHONS).is_dir() and any(Path(file).name in PYTHON for file in files):
        see.append((pythons, f"{enclosure.HOME}/{UV_PYTHONS}"))
    env = {"PYTHONDONTWRITEBYTECODE": "1"} | {key: value for env in CACHES.values() for key, value in env.items()}
    name = re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"
    if other := store.read_settings(name):
        raise Refused(f"Ya hay otro proyecto que se llama {name}, en {other.path}: cámbiale el nombre a esta carpeta, "
                      f"o borra {store.settings_file(name)} si aquel ya no lo usas")  # fmt: skip
    return Settings(name, root, main, see, list(CACHES), env)


def _home_of(tool: str, signs: Sequence[str], files: list[str]) -> Path | None:
    """The program, or its folder, if the project uses it and it is outside of `/usr`, which is always seen."""
    if not any(Path(file).name in signs for file in files) or not (found := shutil.which(tool)):
        return None
    binary = Path(found)
    if binary.resolve().is_relative_to("/usr"):
        return None
    for home in (binary.parent.parent, binary.resolve().parent.parent)["fnm_multishells" in binary.parts :]:  # first the one that lasts
        if tool in WHOLE and (home / WHOLE[tool]).exists() and (home / "bin" / tool).exists() and not store.unsafe(home):
            return home
    return binary
