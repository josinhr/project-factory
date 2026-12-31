"""Another agent looks at the phase, knowing nothing about the one that built it."""

import contextlib
import json
import re

from project_factory.core.result import BadResult, read_review
from project_factory.core.state import PUBLISH, State
from project_factory.flow import agent
from project_factory.flow.body import SHORT
from project_factory.flow.phase import Say, copy
from project_factory.repo.git import Repo
from project_factory.sandbox import workspace
from project_factory.sandbox.enclosure import Space
from project_factory.store import files as store
from project_factory.store.files import Settings


def review(settings: Settings, state: State, say: Say) -> None:
    space = Space(store.workspace(state, ".review"))
    workspace.remove(space)
    copy(Repo(settings.path), state.commit, space)
    say("Otro agente la revisa")
    says = agent.prompt(
        "review", change=state.change, phase=state.phase, phases=len(state.phases), base=state.base, language=settings.language,
        asked=agent.asked(state), short=SHORT,
    )  # fmt: skip
    try:
        end = agent.work(settings, state, space, says, settings.review)
        if agent.did_not_finish(state, end):
            return
        # Its last message, and not a file: the code that it reviews can write in any file of its sandbox
        sent_back, findings = read_review(answer(end.why))
    except (BadResult, RecursionError) as error:
        return state.failed(f"quien revisa no ha dejado su respuesta como se le pide ({error})")
    finally:
        workspace.remove(space)
    if sent_back:
        blocks = [f for f in findings if f["blocks"]]
        note = "\n".join(f"- {f['where']}: {f['when']}" for f in blocks)
        why = f"quien revisa la devuelve: {blocks[0]['when']}"
        return state.back(why, f"Your work is in the folder. Another agent reviewed it and sends it back. Fix this, with a test:\n\n{note}")
    state.findings, state.step = findings, PUBLISH


def answer(said: str) -> object:
    """Without what it says around it. With another verdict there, one of the two may be of the code that it reviews, and none counts."""
    said = said[: said.rfind("}") + 1]
    for start in (mark.start() for mark in re.finditer("{", said)):
        with contextlib.suppress(ValueError):
            if '"verdict"' not in said[:start]:
                return json.loads(said[start:])
    raise BadResult("it has to end with the JSON that was asked for, and only one")
