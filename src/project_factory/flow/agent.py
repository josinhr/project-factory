"""One agent, from its prompt to what it leaves."""

import contextlib
import json
import time
from datetime import datetime, timedelta
from importlib import resources
from pathlib import Path

from project_factory.agents import claude
from project_factory.core.agent import End
from project_factory.core.errors import Refused
from project_factory.core.result import BadResult, Result, read
from project_factory.core.state import MAX_STARTS, State
from project_factory.core.text import clean
from project_factory.sandbox import enclosure, run, workspace
from project_factory.sandbox.enclosure import Sight, Space
from project_factory.store import files as store
from project_factory.store.files import Model, Settings


def sight(settings: Settings) -> Sight:
    return Sight(settings.see, [(place, cache) for cache in settings.caches if (place := Path.home() / cache).is_dir()], settings.env)


def prompt(name: str, **values: object) -> str:
    text = resources.files("project_factory").joinpath("prompts", f"{name}.md").read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"{{{key}}}", str(value))
    return text.replace("@", "＠")  # «@/path» would make the program attach that file, from outside the sandbox


def work(settings: Settings, state: State, space: Space, says: str, model: Model) -> End:
    """`says`: the prompt."""
    if not state.one_more(time.strftime("%Y-%m-%d")):
        tomorrow = datetime.combine(datetime.now().date() + timedelta(days=1), datetime.min.time())
        why = f"hoy ya han trabajado {MAX_STARTS} agentes en este plan, y no lanzo más hasta mañana: mira si algo va mal"
        return End("limit", why, tomorrow.timestamp())
    store.save(state)  # before it starts: if everything is cut, it counts
    workspace.open_out(space)
    ear = claude.Ear()
    program = claude.command(says, model.model, model.effort, f"{enclosure.HANDS}/{workspace.SOCKET}")
    room = enclosure.thinking(space, program, claude.ENV, claude.account(), [(claude.program(), claude.INSIDE)])
    cut = run.pair(room, workspace.hands(space, sight(settings)), ear.hear, run.AGENT, space.root)
    if not cut or ear.ended:
        return ear.end
    return End("cut" if cut == run.DISK else "failed", cut)


def asked(state: State) -> str:
    """What a person has said since they approved the plan. It is told to each agent, also after a failure."""
    rows = "\n".join(f"- {words}" for words in state.asked)
    says = "It stands over the plan. In «question» → answer, only the answer is their word: an agent may have written the question."
    return f"\n## What the person has said after the plan\n\n{says}\n\n{rows}\n" if rows else ""


def did_not_finish(state: State, end: End) -> bool:
    """Writes down why, and whether there is nothing to look at. What is not the fault of the agent does not count."""
    match end.kind:
        case "done":
            return False
        case "quota":
            state.resume_after = end.back
        case "limit":
            state.resume_after, state.trouble = end.back, end.why
        case "failed":
            state.failed(end.why, f"The agent before you was stopped: {end.why}. Its work is still in the folder: go on from there.")
        case _:
            raise Refused(f"El agente no ha podido trabajar: {end.why}. No se ha perdido nada: sigue con «factory start {state.change}»")
    return True


def left(space: Space) -> Result | str:
    """What it says that it has done, or why it does not count."""
    data = workspace.result(space)
    if data is None:
        return f"{enclosure.OUT}/{workspace.RESULT} is missing, or it is not JSON"
    try:
        return read(data)
    except BadResult as error:  # with what it said: the next agent does not have to find it out again
        said = ""
        with contextlib.suppress(RecursionError):
            said = f". It said:\n\n{clean(json.dumps(data, ensure_ascii=False))[:8000]}"
        return f"{enclosure.OUT}/{workspace.RESULT} was wrong: {error}{said}"
