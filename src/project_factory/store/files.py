"""What the factory keeps: the settings of each project, where each plan is, and who is working."""

import contextlib
import fcntl
import json
import os
import re
import signal
import time
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TextIO

from project_factory.core.errors import Busy, Refused
from project_factory.core.state import State, from_data

NAME = "project-factory"
KNOWN = {"path", "main", "language", "see", "caches", "env", "build", "review"}
PRIVATE = (".ssh", ".gnupg", ".config", ".claude", ".local/share", ".local/state", ".mozilla", ".aws", ".kube", ".cargo")
KEYS = (  # of these, not even a part
    ".ssh", ".gnupg", ".aws", ".kube", ".claude", ".config/gh", ".config/git", ".config/gcloud", ".docker",
    ".cargo/credentials", ".cargo/credentials.toml", ".netrc", ".git-credentials", ".npmrc", ".pypirc", ".pgpass", ".azure",
    ".password-store", ".local/share/keyrings", ".local/share/uv/credentials", ".cache/huggingface", ".m2/settings.xml",
    ".m2/settings-security.xml", ".gradle/gradle.properties", ".composer/auth.json", ".config/composer", ".gem/credentials", ".nuget/NuGet",
)
MOVED = {"GNUPGHOME": "", "CLAUDE_CONFIG_DIR": "", "XDG_CONFIG_HOME": "gh", "CARGO_HOME": "credentials.toml"}  # the same, in another place


@dataclass(frozen=True)
class Model:
    model: str
    effort: str = "high"


BUILDS, REVIEWS = Model("claude-sonnet-5-6"), Model("claude-opus-5-6")  # another model finds what the first one does not see


@dataclass(frozen=True)
class Settings:
    name: str
    path: Path
    main: str
    see: Sequence[tuple[Path, str]] = ()
    caches: Sequence[str] = ()  # inside the home folder, here and in the sandbox. One that is not here can appear later
    env: Mapping[str, str] = field(default_factory=dict)
    language: str = "español"  # of what the agents write for the person
    build: Model = BUILDS
    review: Model = REVIEWS


def _folder(variable: str, default: str) -> Path:
    return Path(os.environ.get(variable) or Path.home() / default) / NAME


def settings_file(name: str) -> Path:
    return _folder("XDG_CONFIG_HOME", ".config") / "projects" / f"{name}.toml"


def _data() -> Path:
    return _folder("XDG_DATA_HOME", ".local/share")


def workspace(state: State, what: str = "") -> Path:
    return workspaces() / state.project / (state.branch + what)


def workspaces() -> Path:
    return _folder("XDG_STATE_HOME", ".local/state") / "workspaces"


def save_settings(settings: Settings) -> Path:
    def table(name: str, rows: Mapping[str, str]) -> list[str]:
        return ["", f"[{name}]", *(f"{_quoted(key)} = {_quoted(value)}" for key, value in rows.items())]

    lines = [
        "# Lo que ve un agente de este proyecto. Está fuera del proyecto para que ninguno lo pueda cambiar.",
        f"path = {_quoted(str(settings.path))}",
        f"main = {_quoted(settings.main)}",
        f"language = {_quoted(settings.language)}",
        "# Programas de fuera de /usr que puede leer: <sitio en este equipo>:<sitio dentro>",
        f"see = [{', '.join(_quoted(f'{outside}:{inside}') for outside, inside in settings.see)}]",
        "# Carpetas de tu casa con librerías ya bajadas. Las ve, y lo que cambie en ellas se pierde al acabar",
        f"caches = [{', '.join(map(_quoted, settings.caches))}]",
        *table("env", settings.env),
        *table("build", {"model": settings.build.model, "effort": settings.build.effort}),
        *table("review", {"model": settings.review.model, "effort": settings.review.effort}),
    ]
    file = settings_file(settings.name)
    _write(file, "\n".join(lines) + "\n")
    return file


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def read_settings(name: str) -> Settings | None:
    file = settings_file(name)
    if not file.is_file():
        return None
    try:
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        see = [(Path(outside).expanduser(), inside) for outside, _, inside in (x.rpartition(":") for x in data.get("see", []))]
        if strange := (set(data) - KNOWN) | {f"{t}.{k}" for t in ("build", "review") for k in set(data.get(t, {})) - {"model", "effort"}}:
            raise ValueError(f"no conozco {', '.join(sorted(strange))}")
        if half := [x for x in data.get("see", []) if not re.fullmatch(r"[/~].*:/.+", x)]:
            raise ValueError(f"«{half[0]}» tiene que ser <sitio en este equipo>:<sitio dentro>, los dos enteros")
        settings = Settings(
            name, Path(data["path"]), data["main"], see, data.get("caches", []), data.get("env", {}), data.get("language", "español"),
            replace(BUILDS, **data.get("build", {})), replace(REVIEWS, **data.get("review", {})),
        )  # fmt: skip
    except (ValueError, KeyError, TypeError) as error:
        raise Refused(f"No entiendo los ajustes de {file}: {error}") from error
    return check_settings(settings, file)


def unsafe(shown: Path) -> bool:
    home, real, written = Path.home(), shown.resolve(), Path(os.path.abspath(shown))  # any of them can be a link, also a key or its folder
    keys = [*(home / name for name in KEYS), *(Path(at, name) for variable, name in MOVED.items() if (at := os.environ.get(variable)))]
    return any(place.resolve().is_relative_to(real) for place in (home, *(home / name for name in PRIVATE), *keys)) or any(
        real.is_relative_to(key.resolve()) or written.is_relative_to(key) for key in keys
    )


def check_settings(settings: Settings, file: Path) -> Settings:
    home = Path.home()
    for shown in (*(outside for outside, _ in settings.see), *(place for cache in settings.caches if (place := home / cache).exists())):
        if not shown.exists():
            raise Refused(f"{file} enseña {shown}, que ya no existe: corrige esa línea, o borra el archivo y pasa «factory project»")
        if unsafe(shown):
            raise Refused(f"{file} enseñaría a los agentes tu carpeta personal entera, o tus claves ({shown})")
    return settings


def settings_of(path: Path) -> Settings | None:
    """The ones of the project in that folder."""
    return read_settings(name) if (name := name_of(path)) else None


def name_of(path: Path) -> str:
    """Of the project in that folder, also when the rest of its settings is wrong."""
    return next((file.stem for file in sorted(settings_file("x").parent.glob("*.toml")) if _path_in(file) == path), "")


def folder_of(project: str) -> Path | None:
    return _path_in(file) if (file := settings_file(project)).is_file() else None


def _path_in(file: Path) -> Path | None:
    """Only that line: what is wrong in the settings of one project is said there, and does not stop the others."""
    try:
        line = re.search(r"(?m)^\s*path\s*=.*$", file.read_text(encoding="utf-8"))
        return Path(tomllib.loads(line[0] if line else "")["path"])
    except (ValueError, KeyError, TypeError):
        return None


def _state_file(project: str, change: str) -> Path:
    return _data() / project / f"{change}.json"


def save(state: State) -> None:
    _write(_state_file(state.project, state.change), json.dumps(state.data(), indent=1))


def load(project: str, change: str) -> State | None:
    file = _state_file(project, change)
    return _read(file) if file.is_file() else None


def every() -> list[State]:
    """The ones that can be read: a broken one does not stop the others."""
    return [state for file in _states() if (state := _try(file))]


def broken() -> list[Path]:
    return [file for file in _states() if not _try(file)]


def _states() -> list[Path]:
    return sorted(_data().glob("*/*.json"))


def _try(file: Path) -> State | None:
    with contextlib.suppress(Refused):
        return _read(file)
    return None


def _read(file: Path) -> State:
    try:
        return from_data(json.loads(file.read_text(encoding="utf-8")))
    except (ValueError, TypeError) as error:
        raise Refused(f"No entiendo {file}: {error}") from error


def _write(file: Path, text: str) -> None:
    """Apart, and swapped in one go: a cut leaves the one before."""
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    new = file.with_suffix(".new")
    with new.open("w", encoding="utf-8") as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    new.replace(file)


@contextlib.contextmanager
def alone(who: str) -> Iterator[None]:
    """One agent at a time. If the program dies, the system opens the lock."""
    file = _data() / "lock"
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with file.open("a+", encoding="utf-8") as lock:
        until = time.monotonic() + 5  # seconds: the timer may be looking at GitHub
        while not _closes(lock, fcntl.LOCK_EX):
            if time.monotonic() > until:
                lock.seek(0)
                raise Busy(f"Ya hay un agente trabajando, en {lock.read().partition(' ')[0]}, y van de uno en uno: no he hecho nada. "
                           "Repite la orden cuando acabe: lo dice «factory status»")  # fmt: skip
            time.sleep(0.1)
        lock.truncate(0)
        lock.write(f"{who} {os.getpid()}")
        lock.flush()
        yield


def _closes(lock: TextIO, how: int) -> bool:
    try:
        fcntl.flock(lock, how | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def working() -> str:
    """Who has the lock, and the number of its process, or nothing."""
    file = _data() / "lock"
    if not file.exists():
        return ""
    with file.open("r", encoding="utf-8") as lock:
        return "" if _closes(lock, fcntl.LOCK_SH) else lock.read()


def _mark(project: str, change: str) -> Path:
    return _data() / project / f"{change}.stopped"


def stopped(state: State) -> bool:
    return _mark(state.project, state.change).exists()


def set_stopped(state: State, now: bool) -> None:
    if now:
        _mark(state.project, state.change).touch()
    else:
        _mark(state.project, state.change).unlink(missing_ok=True)


def stop(project: str, change: str) -> None:
    """Apart from the state, which belongs to who is working. Then that one ends as with Ctrl+C: it saves everything."""
    if (mark := _mark(project, change)).parent.is_dir():  # if not, nothing has been saved yet
        mark.touch()
    told = False
    for _ in range(150):
        name, _, process = working().partition(" ")
        if name != f"{project}/{change}" or not process.isdecimal():
            return
        if not told:  # only once: another one would cut what it does to end well
            with contextlib.suppress(ProcessLookupError):
                os.kill(int(process), signal.SIGTERM)
            told = True
        time.sleep(0.2)
    raise Refused("No acaba de parar: míralo con «factory status»")
