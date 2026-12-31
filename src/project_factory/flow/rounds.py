"""One round of a plan: what has happened on GitHub, and the steps that can be done now."""

import time
from dataclasses import replace

from project_factory.core.errors import Refused
from project_factory.core.state import BUILD, CHECK, DONE, ONCE_MORE, OPEN, PUBLISH, REVIEW, STAY, WITHOUT, YES, State
from project_factory.desktop import session
from project_factory.flow import phase, status
from project_factory.flow.phase import Say
from project_factory.flow.publish import publish
from project_factory.flow.review import review
from project_factory.repo.git import Repo
from project_factory.repo.github import GitHub
from project_factory.sandbox import workspace
from project_factory.sandbox.enclosure import Space
from project_factory.store import files as store
from project_factory.store.files import Settings

STEPS = {BUILD: phase.build, CHECK: phase.check, REVIEW: review, PUBLISH: publish}
REST, LONGEST = 15 * 60, 4 * 60 * 60  # after something fails outside, such as the network: each time a little longer


def go_on(state: State, say: Say) -> None:
    """Until it needs a person, or something that is not here. What fails is written in the state, for the next round and for the person."""
    waits = state.resume_after > time.time()
    try:
        if not (settings := store.read_settings(state.project)):
            raise Refused(f"Faltan los ajustes de {state.project}: pasa «factory project» en su carpeta")
        state = _since_last_time(settings, state)
        while state.step in STEPS and not state.waiting_for and not store.stopped(state) and state.resume_after <= time.time():
            state.trouble, tried = "", state.attempts
            STEPS[state.step](settings, state, say)
            if state.attempts > tried and not state.waiting_for:
                say(f"No vale: {state.failure}. Lo intenta otra vez")
            state.slips = 0
            store.save(state)
        if state.step in (OPEN, DONE) or state.waiting_for:
            state.trouble = ""
    except Exception as error:  # also what nobody expected: without a rest it would be repeated every few minutes
        state.trouble = str(error) if isinstance(error, Refused) else f"error inesperado ({type(error).__name__}: {error})"
        if state.step in STEPS and not waits:
            state.resume_after = max(state.resume_after, time.time() + min(REST * 2**state.slips, LONGEST))
            state.slips += 1
        raise
    finally:
        news = status.turn(state)
        if state.trouble and not state.warned or news and not state.trouble and news != state.told:
            session.notify(f"{state.change}: {status.doing(state)}", "\n".join(status.lines(state)[1:]))
        state.warned, state.told = bool(state.trouble), state.told if state.trouble else news
        store.save(state)
    say("\n".join(status.lines(state)))


def _since_last_time(settings: Settings, state: State) -> State:
    """What the person has done on GitHub. It also undoes a question that is no longer one."""
    repo, hub = Repo(settings.path), GitHub(settings.path)
    asked = state.waiting_for["kind"] if state.waiting_for else ""
    if asked == "main":
        return _from_main(settings, repo, hub, state)
    if asked not in ("", "closed"):
        return state
    if not state.base:  # the person wants the phase from the beginning
        workspace.remove(Space(store.workspace(replace(state, turn=state.turn - 1))))
        return _from_main(settings, repo, hub, state.begin(state.phase, state.turn, state.asked))
    there = hub.state(state.address) if state.address else "OPEN"
    if there == "OPEN":
        state.waiting_for = None  # it may have been closed, and opened again
        state.checks = hub.checks(state.address) if state.step == OPEN else ""
        return state
    if state.step != OPEN:
        state.ask("late", "La PR se ha fusionado o cerrado con tu último cambio a medias. ¿Qué hago?", [WITHOUT, STAY])
    elif there == "CLOSED" and not asked:
        state.ask("closed", f"La PR de la fase {state.phase} se ha cerrado sin fusionar: {state.address}. ¿Qué hago?", [ONCE_MORE, STAY])
    elif there == "MERGED":
        state.waiting_for = None
        workspace.remove(Space(store.workspace(state)))
        return _from_main(settings, repo, hub, state.begin(state.phase + 1))
    return state


def _from_main(settings: Settings, repo: Repo, hub: GitHub, state: State) -> State:
    """The phase starts from the main branch of now, if the plan that is there is the one that the person approved."""
    hub.fetch(settings.main)
    state.start_from(repo.main(settings.main))
    plan = phase.read_plan(repo, state.base, state.change)
    if not plan or plan.problem:
        why = plan.problem if plan else "no está, o está dos veces"
        why = f"No puedo seguir con el plan de la rama {settings.main}: {why}. Corrígelo ahí y sigo solo, o páralo con «factory stop»."
        state.ask("main", why, [])
    elif plan.fingerprint != state.fingerprint:
        why = f"El plan ha cambiado en la rama {settings.main}, y no es el que aprobaste"
        state.ask("main", f"{why}. ¿Sigo con el de ahora? Si no, corrígelo ahí y sigo solo.", [YES], offers=plan.fingerprint)
    elif (left := plan.open_phases) and left[0] < state.phase:  # undone, or merged into another branch
        state.ask("main", f"La fase {left[0]} se fusionó, pero en la rama {settings.main} de ahora tiene casillas sin marcar. "
                          "Ponla ahí y sigo solo, o páralo con «factory stop».", [])  # fmt: skip
    else:  # a person may have done one by hand
        state.waiting_for, state.phases = None, plan.phases
        state.phase, state.step = (left[0], state.step) if left else (len(plan.phases), DONE)
    return state
