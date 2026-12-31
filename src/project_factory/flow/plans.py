"""What a person can do with a plan: start it, answer, ask for a change and stop it."""

import contextlib
import traceback
from collections.abc import Iterator
from pathlib import Path

from project_factory.agents import claude
from project_factory.core.errors import Busy, Refused
from project_factory.core.state import DONE, OPEN, State
from project_factory.desktop import session
from project_factory.flow import phase, status
from project_factory.flow.phase import Say
from project_factory.flow.rounds import go_on
from project_factory.harness.files import Plan
from project_factory.repo.git import Repo, root_of
from project_factory.repo.github import GitHub
from project_factory.repo.keys import with_keys
from project_factory.sandbox import workspace
from project_factory.sandbox.enclosure import Space
from project_factory.store import files as store
from project_factory.store.files import Settings


def start(folder: Path, change: str, say: Say) -> None:
    settings = _settings(folder)
    with store.alone(f"{settings.name}/{change}"):
        if other := next((s for s in _open_in(settings.name) if s.change != change and not store.stopped(s)), None):
            raise Refused(f"{settings.name} ya tiene un plan en marcha: {other.change}. Para empezar otro, páralo antes con «factory stop»")
        state = store.load(settings.name, change) or _new(settings, change, say)
        if state.step == DONE:
            raise Refused(f"El plan «{change}» ya está terminado. Si este es otro, ponle otro nombre a su carpeta")
        state.trouble, state.resume_after, state.slips = "", 0, 0  # the person has looked at it: there is nothing to wait for
        _open(state)
        go_on(state, say)
    _watch()


def answer(folder: Path, words: str, say: Say) -> None:
    with _mine(folder) as state:
        if not state.waiting_for:
            raise Refused("No hay ninguna pregunta que contestar")
        if state.answer(words):
            _open(state)
            go_on(state, say)
        else:
            store.set_stopped(state, True)
            say("\n".join(status.lines(state)))
    _watch()


def fix(folder: Path, words: str, say: Say) -> None:
    """A person has tried the pull request and wants something else."""
    with _mine(folder) as state:
        if state.waiting_for or state.step != OPEN:
            raise Refused(f"Ahora no hay una PR que cambiar. {status.lines(state)[0]}")
        if GitHub(_settings(folder).path).state(state.address) != "OPEN":
            raise Refused("Esa PR ya está fusionada o cerrada")
        state.rebuild(words)
        _open(state)
        go_on(state, say)
    _watch()


def stop(folder: Path, say: Say) -> None:
    project = store.name_of(_root(folder))
    at_work, _, change = store.working().partition(" ")[0].partition("/")
    if at_work != project or not project:  # nobody is working here: neither with a plan that is not saved yet
        change = _current(project).change
    store.stop(project, change)
    _watch()
    state = store.load(project, change)
    say("\n".join(status.lines(state)) if state else f"{change}: parado antes de empezar")


def run(say: Say) -> None:
    """One look at each plan that is open. If something is already working, there is nothing to do."""
    for known in store.every():
        if known.step == DONE or store.stopped(known) or store.working():
            continue
        with contextlib.suppress(Busy), store.alone(f"{known.project}/{known.change}"):
            state = store.load(known.project, known.change)  # it may have changed while the lock was not ours
            if state and not store.stopped(state):
                try:
                    go_on(state, say)
                except Exception as error:  # it is in its state, and the others go on. What nobody expected goes whole to the journal
                    say(f"{state.change}: {error if isinstance(error, Refused) else ''.join(traceback.format_exception(error))}")
    for file in store.broken():
        if not (told := file.with_suffix(".told")).exists():
            told.touch()
            session.notify("Un plan no se puede leer", f"{file}: los demás siguen. Mira «factory status»")
    _watch()


def _open(state: State) -> None:
    """From here on it goes on by itself, also if this program is cut."""
    store.set_stopped(state, False)
    state.told, state.warned = "", False
    store.save(state)
    _watch()


def _watch() -> None:
    session.watch(any(state.step != DONE and not store.stopped(state) for state in store.every()))


@contextlib.contextmanager
def _mine(folder: Path) -> Iterator[State]:
    """The plan of this project, read when nobody else can change it."""
    settings = _settings(folder)
    with store.alone(f"{settings.name}/{_current(settings.name).change}"):
        yield _current(settings.name)


def _current(project: str) -> State:
    """The one that is going on, or else the one that is stopped."""
    if not (there := _open_in(project)):
        raise Refused(f"{project or 'Este proyecto'} no tiene ningún plan en marcha{'' if project else _elsewhere()}")
    there = [state for state in there if not store.stopped(state)] or there
    if len(there) > 1:
        names = ", ".join(state.change for state in there)
        raise Refused(f"Hay varios planes, y todos están parados: {names}. Para seguir con uno, «factory start <cambio>»")
    return there[0]


def _open_in(project: str) -> list[State]:
    return [state for state in store.every() if state.project == project and state.step != DONE]


def _settings(folder: Path) -> Settings:
    root = _root(folder)
    if not (settings := store.settings_of(root)):
        raise Refused(f"{root.name} no está preparado: pasa antes «factory project»{_elsewhere()}")
    return settings


def _root(folder: Path) -> Path:
    try:
        return root_of(folder)
    except Refused as error:
        raise Refused(f"{error}{_elsewhere()}") from error


def _elsewhere() -> str:
    """The person may be following an advice of the factory, in a folder that is not the one of that plan."""
    there = sorted({str(place) for state in store.every() if state.step != DONE and (place := store.folder_of(state.project))})
    return f". Si es para un plan ya empezado, en su carpeta: {', '.join(there)}" if there else ""


def _new(settings: Settings, change: str, say: Say) -> State:
    """Only a plan that is saved in the main branch and that a person has approved."""
    repo = Repo(settings.path)
    say("Compruebo que el proyecto está bien antes de empezar")
    ready(repo, settings.main, say)
    hub = GitHub(settings.path)
    hub.fetch(settings.main)
    base = repo.main(settings.main)
    plan = phase.read_plan(repo, base, change)
    if why := _not_ready(plan, change):
        mine = repo.commit(f"refs/heads/{settings.main}")
        if mine and not _not_ready(phase.read_plan(repo, mine, change), change):
            why = f"El plan «{change}» está bien en tu rama {settings.main}, pero no en el remoto: súbelo antes"
        raise Refused(why)
    assert plan  # noqa: S101 — it has just been looked at
    state = State(settings.name, change, plan.fingerprint, base, plan.phases, plan.open_phases[0])
    for taken in ("factory", f"factory/{state.branch}", state.branch):
        if repo.commit(f"refs/heads/{taken}") or (taken == state.branch and hub.url and hub.head(taken)):
            raise Refused(f"El proyecto ya tiene una rama «{taken}», y la factoría necesita ese nombre: cámbiaselo o bórrala")
    workspace.remove(Space(store.workspace(state)))  # of another try of the same plan, from another commit
    command = phase.verify_command(repo, base)
    fine, said = phase.try_out(settings, repo, base, command, store.workspace(state, ".check"))
    if not fine:
        raise Refused(f"El proyecto ya falla antes de empezar, con «{command}». {phase.HINT}. Lo que ha dicho:\n{said[-1500:]}")
    return state


def _not_ready(plan: Plan | None, change: str) -> str:
    if not plan:
        return f"No hay ningún plan «{change}» guardado en la rama principal"
    if plan.problem:
        return f"No puedo llevar el plan «{change}»: {plan.problem}"
    if not plan.approved:
        return f"Falta tu aprobación en el plan «{change}»: rellena approved_at y approved_with"
    return "" if plan.open_phases else f"El plan «{change}» ya tiene todas las casillas marcadas"


def ready(repo: Repo, main: str, say: Say) -> None:
    """What would be missed only after an agent has worked for an hour. Before Git goes to the network: `gh` gives up sooner."""
    repo.identity()
    claude.program()
    claude.account()
    with_keys(repo, commit := repo.main(main), commit, {})  # whether this gitleaks understands what it is going to be asked
    if why := GitHub(repo.path).closed_to_us():
        say(f"{why}. Puedo trabajar, pero lo que haga se queda en este equipo, sin PR")
