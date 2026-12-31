"""How each plan is, and what the person has to do."""

import time
from pathlib import Path
from typing import Any

from project_factory.core.state import BUILD, CHECK, DONE, OPEN, PUBLISH, RED, REVIEW, RUNNING, TEXTS, State
from project_factory.store import files as store

DOING = {BUILD: "construyendo", CHECK: "comprobando", REVIEW: "revisando", PUBLISH: "subiendo la PR"}
YOURS = {
    "": "Te toca: mírala y, si GitHub no está en rojo, fusiónala",
    RUNNING: "GitHub todavía la está comprobando: espera a que acabe",
    RED: "Te toca: GitHub está en rojo, y así no hay que fusionarla. Mira ahí qué ha fallado",
}


def data() -> list[dict[str, Any]]:
    """For a program: the state, what it is doing, and what a person reads, because the options of a question are kept by their key."""
    return [state.data() | {"doing": doing(state), "says": lines(state)} for state in store.every()]


def every(here: Path) -> list[str]:
    """`here`: the folder of the person. An order is given in the one of its project, and this list has the plans of all of them."""
    known = store.every()
    said = [line for state in known for line in [*lines(state), *_away(state, here)]]
    said += [f"No entiendo {file}: ese plan no puede seguir, los demás sí" for file in store.broken()]
    at_work = store.working().partition(" ")[0]
    if at_work and at_work not in {f"{state.project}/{state.change}" for state in known}:
        said.append(f"{at_work}: compruebo el proyecto antes de empezar")
    return said or ["No hay ningún plan en marcha"]


def _away(state: State, here: Path) -> list[str]:
    there = store.folder_of(state.project)
    return [f"  Sus órdenes se dan en su carpeta: {there}"] if there and state.step != DONE and not here.is_relative_to(there) else []


def doing(state: State) -> str:
    if state.step == DONE:
        return "terminado"
    if store.stopped(state):
        return "parado por ti" if state.waiting_for else f"parado por ti: sigue con «factory start {state.change}»"
    if state.waiting_for:
        return "espera tu respuesta"
    if state.step == OPEN:
        return f"PR abierta: {state.address}"
    if state.resume_after > time.time():
        return f"espera {when(state.resume_after)}"
    if store.working().startswith(f"{state.project}/{state.change} "):
        return DOING[state.step]
    return f"parado: sigue solo en unos minutos, o ya con «factory start {state.change}»"


def when(moment: float) -> str:
    """With the day, if it is not today: the quota of the week can take days."""
    then = time.localtime(moment)
    return time.strftime("a las %H:%M" if then[:3] == time.localtime()[:3] else "al %d/%m a las %H:%M", then)


def lines(state: State) -> list[str]:
    said = [f"{state.change} ({state.project}): fase {min(state.phase, len(state.phases))} de {len(state.phases)}, {doing(state)}"]
    if state.trouble:
        said.append(f"  No ha podido seguir: {state.trouble}")
    if state.attempts and not state.waiting_for:
        said.append(f"  El intento anterior no ha valido: {state.failure}")
    if asks := state.waiting_for:
        said.append(f"  {asks['text']}")
        said += [f"    {mark} {TEXTS.get(o, o)}{' (recomendado)' * (o == asks['recommended'])}" for mark, o in state.rows.items()]
        if asks["options"] or asks["kind"] != "main":
            said.append(f"  Contesta con {state.ways}")
    elif state.step == OPEN:
        checks = "" if store.stopped(state) else state.checks  # nobody looks at GitHub for a plan that is stopped
        said.append(f'  {YOURS[checks]}, o pide un cambio con «factory fix "…"»')
    return said


def turn(state: State) -> str:
    """What the person would want to know now, or nothing."""
    if state.waiting_for:
        return str(state.waiting_for["text"])
    if state.step == OPEN and state.checks == RUNNING:
        return "" if state.told.endswith(" red") else state.told  # nothing new until it ends, and after a red any end is new
    return f"{doing(state)} {state.on}{' red' * (state.checks == RED)}" if state.step in (OPEN, DONE) else ""
