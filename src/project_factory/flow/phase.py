"""One phase, from the plan to a checked branch."""

import json
import re
import shutil
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from project_factory.agents import claude
from project_factory.core.errors import Refused, Spoiled
from project_factory.core.result import ALL, Result, limits
from project_factory.core.state import CHECK, NO, REVIEW, YES, State
from project_factory.core.text import names
from project_factory.flow import agent
from project_factory.harness import files as harness
from project_factory.repo.git import Repo
from project_factory.repo.github import GitHub
from project_factory.sandbox import workspace
from project_factory.sandbox.enclosure import Space
from project_factory.store import files as store
from project_factory.store.files import Settings

Say = Callable[[str], None]
GUIDE = "AGENTS.md"
LAST = "This is the last phase: in the end, archive the change, as `.agents/skills/rpi-verify/SKILL.md` says, if it is not archived yet."
HINT = ("La copia está limpia, sin «node_modules» ni «.venv», y sin internet: la orden tiene que instalar lo que usa, como «npm ci && …». "
        "Si le falta algo que se baja, pasa tú esa orden una vez en tu terminal y vuelve a probar")  # fmt: skip
INTERRUPTED = "Another agent started this phase and was interrupted. Its work is still in the folder: look at it and go on from there."
CHANGED = "Somebody has changed the pull request. The folder has what is there now: do the last change that the person asked for, on top."
UNTIL_NOW = "Until now, this was said of the phase. Your result takes its place: keep what is still true, and correct the rest"


def verify_command(repo: Repo, commit: str) -> str:
    command = harness.verify_command(repo.read(commit, GUIDE)) if GUIDE in repo.files(commit) else ""
    if not command:
        raise Refused(f"{GUIDE} no dice con qué orden se comprueba el proyecto (**Verify command:**)")
    return command


def try_out(settings: Settings, repo: Repo, commit: str, command: str, root: Path) -> tuple[bool, str]:
    """The verify command in a clean copy of that commit: what an agent has left outside of Git does not help."""
    space = Space(root)
    workspace.remove(space)
    copy(repo, commit, space)
    workspace.open_out(space)
    try:
        return workspace.check(space, command, agent.sight(settings))
    finally:
        workspace.remove(space)


def read_plan(repo: Repo, commit: str, change: str) -> harness.Plan | None:
    return harness.find_plan(repo.files(commit), change, lambda path: repo.read(commit, path))


def build(settings: Settings, state: State, say: Say) -> None:
    """One attempt. It leaves in `state` what comes next."""
    repo, space = Repo(settings.path), Space(store.workspace(state))
    _catch_up(settings, repo, state, space, say)
    note = state.note
    if space.copy.is_dir():
        note = note or INTERRUPTED
    else:
        copy(repo, state.on, space)
    if state.result:  # with a limit: all of it goes in the order that starts the agent, and Linux has one
        note = f"{note}\n\n{UNTIL_NOW}:\n\n{json.dumps(state.result, ensure_ascii=False)[:12_000]}".strip()
    say(f"Fase {state.phase} de {len(state.phases)}: {state.phases[state.phase - 1]}. El agente está trabajando")
    plan = read_plan(repo, state.base, state.change)  # a person may have done the ones after this one by hand
    last = LAST if state.phase == len(state.phases) or plan and plan.open_phases[-1:] == [state.phase] else "Do not archive the change."
    says = agent.prompt(
        "build", change=state.change, phase=state.phase, phases=len(state.phases), base=state.base, language=settings.language,
        asked=agent.asked(state), last=last, note=f"\n## What happened before\n\n{note}\n" if note else "",
        limits=limits(), all=ALL, measure=workspace.MEASURE,
    )  # fmt: skip
    if agent.did_not_finish(state, agent.work(settings, state, space, says, settings.build)):
        return
    result = agent.left(space)
    if isinstance(result, str):
        note = f"The work is in the folder. If it is finished, only its result has to be written again: {result}"
        return state.failed("no ha dejado su resultado como se le pide", note)
    if result.outcome != "done":
        return _ask(state, result)
    if state.commit not in ("", state.on):  # it is still the same commit: the last agent only speaks of what it has corrected
        result = replace(result, commit_message=state.result["commit_message"])
    try:
        message, who = _message(result), repo.identity()
        if not (bundle := workspace.pack(space, state.on, message, who, agent.sight(settings))):
            return state.failed("el agente no ha cambiado nada", "You said that it was done, but no file has changed.")
        state.commit = repo.take(bundle, f"refs/project-factory/{state.branch}", state.on, message, who)
    except Spoiled as error:
        return state.failed("no se puede recoger su trabajo", f"Your work is in the folder, but it cannot be collected: {error}")
    state.result, state.step = asdict(result), CHECK


def _message(result: Result) -> str:
    """Signed by the factory, and not by what the agent believes that it is. It is also text for GitHub."""
    lines = [line.rstrip() for line in result.commit_message.strip().splitlines() if not line.lower().startswith("co-authored-by:")]
    return re.sub(r"\n{3,}", "\n\n", inert("\n".join(lines))).strip() + f"\n\n{claude.SIGNS}"


def inert(text: str) -> str:
    """GitHub tells a person when it reads their name with an «@», and closes an issue when it reads its number."""
    return re.sub(r"(?i)#(?=\d)|\bgh-(?=\d)", "no. ", text.replace("@", "＠"))


def _catch_up(settings: Settings, repo: Repo, state: State, space: Space, say: Say) -> None:
    """What the person has added to the pull request on GitHub is good, and the next change goes on top."""
    if not state.address:
        return
    hub = GitHub(settings.path)
    if (there := hub.head(state.branch)) in ("", state.on):
        return
    hub.bring(state.branch, f"refs/project-factory/{state.branch}")
    hub.fetch(settings.main)
    base = repo.git("merge-base", there, repo.main(settings.main)).strip()
    workspace.remove(space)
    state.base, state.on, state.commit, state.trusted, state.allowed = base, there, there, there, there
    state.note = CHANGED  # what was said of the work of before is no longer true
    say("La PR tiene algo que no es de la factoría: el agente empieza de nuevo encima, y lo que hubiera a medias no se usa")


def copy(repo: Repo, commit: str, space: Space) -> None:
    """Apart, and with its name when it is whole. Nobody else in this computer can read it."""
    new = space.root / "new"
    shutil.rmtree(new, ignore_errors=True)
    space.root.mkdir(parents=True, exist_ok=True, mode=0o700)
    repo.clone(commit, new)
    new.rename(space.copy)


def _ask(state: State, result: Result) -> None:
    first = [*result.questions, {"text": result.notes, "options": [], "recommended": ""}][0]
    state.ask("agent", first["text"], first["options"], first["recommended"])


def check(settings: Settings, state: State, say: Say) -> None:
    """Whether it is really done, whatever the agent says."""
    repo = Repo(settings.path)
    say("El agente ha acabado. Lo compruebo en una copia limpia")
    try:
        plan = _agreed(repo, state)
    except Spoiled as error:
        return state.back("no se puede recoger su trabajo", f"Your work is in the folder, but it cannot be collected: {error}")
    if not plan:
        return
    if state.phase in plan.open_phases:
        return state.back("quedan casillas sin marcar", "You said that it was done, but there are boxes of this phase without a tick.")
    before = read_plan(repo, state.base, state.change)
    if before and before.fingerprint == plan.fingerprint and any(
        n != state.phase and old != new for n, (old, new) in enumerate(zip(before.boxes, plan.boxes, strict=True), 1)
    ):
        note = "You ticked or cleared boxes of other phases. Leave them as they were: only the ones of your phase change."
        return state.back("ha marcado casillas de otra fase", note)
    if not plan.open_phases and f"{harness.CHANGES}{state.change}/plan.md" in repo.files(state.commit):
        return state.back("falta archivar el cambio", "This was the last phase, and the change is still in openspec/changes/: archive it.")
    if missing := [c["text"] for c in state.result["criteria"] if not c["met"]]:
        return state.back(
            f"no cumple: {missing[0]}", "You said that it was done, but these are not met:\n" + "\n".join(f"- {m}" for m in missing)
        )
    command = verify_command(repo, state.trusted)
    fine, said = try_out(settings, repo, state.commit, command, store.workspace(state, ".check"))
    if not fine:
        note = f"You said that it was done, but `{command}` fails in a clean copy of your commit. The last thing it said:\n\n{said[-6000:]}"
        return state.back("la comprobación no pasa en una copia limpia", note, said)
    if repo.keep(state.commit, f"factory/{state.branch}", state.kept):
        state.kept = state.commit
    else:
        say(f"Tu rama factory/{state.branch} no la muevo: la tienes abierta, o con algo tuyo. Lo nuevo se ve con {state.look()}")
    state.step = REVIEW


def _agreed(repo: Repo, state: State) -> harness.Plan | None:
    """The plan, if it and the way of checking it are still the ones that a person approved. If not, it asks."""
    plan = read_plan(repo, state.commit, state.change)
    before, after = (measures(repo, commit) for commit in (state.trusted, state.commit))
    if not plan or not after[GUIDE]:
        state.back("ha borrado el plan, o hay dos, o falta la orden de comprobar",
                   f"Your commit has to have one plan of the change, open or archived but not both, "
                   f"and the verify command of {GUIDE}.")  # fmt: skip
    elif plan.fingerprint != state.fingerprint:
        state.ask("plan", "El agente ha cambiado lo que aprobaste del plan (el objetivo, las fases o los specs). "
                          f"Míralo con {state.look(f' -- {harness.CHANGES}')}. ¿Vale?", [YES, NO], offers=plan.fingerprint)  # fmt: skip
    elif other := sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name)):
        what = f"cómo se comprueba el proyecto: {names(other)}"
        state.ask("checks", f"El agente ha cambiado {what}. Míralo con {state.look()}. ¿Vale?", [YES, NO])
    else:
        state.phases = plan.phases
        return plan
    return None


def measures(repo: Repo, commit: str) -> dict[str, str]:
    tree = repo.tree(commit)
    command = harness.verify_command(repo.read(commit, GUIDE)) if GUIDE in tree else ""
    return harness.measures(command, tree, lambda path: repo.read(commit, path))
