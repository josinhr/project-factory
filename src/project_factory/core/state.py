"""Where a plan is, and which step comes next. It opens no files."""

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from project_factory.core.errors import Refused

VERSION = 1
MAX_ATTEMPTS = 2
BUILD, CHECK, REVIEW, PUBLISH, OPEN, DONE = STEPS = ("build", "check", "review", "publish", "open", "done")
RED, RUNNING = "red", "running"  # how GitHub has the pull request. If it is not known, or there is nothing wrong, nothing
MAX_STARTS = 12  # agents of one plan in one day, whatever goes wrong
# An option is kept by its key, so that it can be said in another language. The ones of an agent are kept as it wrote them
YES, NO, REMOVE, AGAIN, STAY, AFRESH = ":yes", ":no", ":remove", ":again", ":stay", ":afresh"
ON_TOP, WITHOUT, ONCE_MORE = ":on-top", ":without", ":once-more"
TEXTS = {
    YES: "Sí, vale", NO: "No: que lo haga otra vez sin cambiarlo", REMOVE: "No: quítalo", AGAIN: "Intentarlo otra vez",
    AFRESH: "Empezar la fase de nuevo, desde la rama principal de ahora", ON_TOP: "Rehaz el cambio encima de lo que hay ahora",
    STAY: "Dejarlo parado", WITHOUT: "Sigue sin él", ONCE_MORE: "Hacerla otra vez",
}  # fmt: skip
FREE = ("agent", "attempts", "closed")  # the questions that any words can answer
ACCEPTS = {"plan": "fingerprint", "checks": "trusted", "files": "allowed", "keys": "no_keys"}  # what a yes to each one makes good
# A yes and nothing else: «sí, pero…» or «no estoy seguro» are not one. A no can say what is wanted: «no, …»
A_YES = r"(sí|si|yes|vale|ok|claro( que s[ií])?|adelante|de acuerdo|por supuesto|s[uú]bel[oa]s?)"
AGREES = re.compile(rf"{A_YES}([\s,.;:!]+({A_YES}|hazlo|sigue|por favor|gracias))*")
REFUSES = re.compile(r"no(\s*[,.;:].*)?", re.DOTALL)
A_STAY = r"(no|para|nada|gracias|no hagas nada|d[eé]jal[oa]( parad[oa])?)"
STAYS = re.compile(rf"{A_STAY}([\s,.;:!]+{A_STAY})*")
UNDO = "Revierte esta PR. Si el plan dice algo más en esta fase, eso va antes."  # of a result saved by the version before


@dataclass
class State:
    project: str
    change: str
    fingerprint: str
    base: str  # the commit of the main branch from which the current phase starts
    phases: list[str]
    phase: int
    on: str = ""  # on top of what the next commit goes: the base, or what is already in the pull request
    trusted: str = ""  # the commit whose way of checking the project is good for a person
    address: str = ""  # of the pull request of this phase
    checks: str = ""  # RED or RUNNING, the last time that somebody looked
    kept: str = ""  # the last commit that the factory left in the branch of the project
    commit: str = ""  # what the last agent has left
    allowed: str = ""  # the commit whose files that run by themselves are good for a person
    no_keys: str = ""  # the commit whose keys are false, says a person
    step: str = BUILD
    turn: int = 1  # how many times this phase has started from the beginning
    trouble: str = ""  # why the last round could not go on
    slips: int = 0  # how many times in a row
    told: str = ""  # what was last said on the desktop
    warned: bool = False  # and whether the trouble of now was said too
    starts: dict[str, int] = field(default_factory=dict)  # agents, by day
    waiting_for: dict[str, Any] | None = None  # a question, with its options
    attempts: int = 0
    failure: str = ""  # why the last one was not good, for the person
    note: str = ""  # what the next agent has to know about what happened before
    resume_after: float = 0
    result: dict[str, Any] = field(default_factory=dict)  # what the one that built has left
    findings: list[dict[str, Any]] = field(default_factory=list)  # what the reviewer saw and does not send it back
    asked: list[str] = field(default_factory=list)  # what the person has asked for or decided in this phase
    pull_requests: list[str] = field(default_factory=list)
    version: int = VERSION

    def __post_init__(self) -> None:
        self.on, self.trusted, self.allowed = self.on or self.base, self.trusted or self.base, self.allowed or self.base

    @property
    def branch(self) -> str:
        return f"{self.change}-{self.phase}" + (f"-again-{self.turn}" if self.turn > 1 else "")

    def look(self, only: str = "") -> str:
        """The order that shows a person what the last agent has left: `git branch` does not."""
        return f"«git diff {self.on[:12]} refs/project-factory/{self.branch}{only}»"

    def start_from(self, base: str) -> None:
        self.base = self.on = self.trusted = self.allowed = base

    def begin(self, phase: int, turn: int = 1, asked: list[str] | None = None) -> "State":
        """A phase from the beginning, still without its base. What was agreed in the plan, and the history, stay."""
        new = State(self.project, self.change, self.fingerprint, "", self.phases, phase, turn=turn, asked=asked or [])
        new.starts, new.pull_requests = self.starts, self.pull_requests
        return new

    def one_more(self, day: str) -> bool:
        """Counts another agent, or says that there have been too many."""
        self.starts = {day: self.starts.get(day, 0) + 1}
        return self.starts[day] <= MAX_STARTS

    def failed(self, why: str, note: str = "", said: str = "") -> None:
        """One attempt less, and the same step again. After the last one, a person decides, with the end of what the check `said`."""
        self.attempts += 1
        self.failure, self.note = why.rstrip(". "), note
        if self.attempts >= MAX_ATTEMPTS:
            more = f" El trabajo se ve con {self.look()}." if self.commit not in ("", self.on) else ""
            if said:
                more += " Lo último que dijo:" + "".join(f"\n    {line}" for line in said[-800:].splitlines()[-8:] if line.strip())
            self.ask("attempts", f"La fase {self.phase} ha fallado {self.attempts} veces: {self.failure}. ¿Qué hago?{more}", [AGAIN, STAY])

    def back(self, why: str, note: str, said: str = "") -> None:
        """What was built is not good: another agent goes on from there."""
        self.step = BUILD
        self.failed(why, note, said)

    def rebuild(self, words: str) -> None:
        """A person has said what has to change: the count starts again."""
        self.asked.append(words)
        self.note = (
            "The person has said something new: the last thing of the list above. Do that, and leave the rest of the phase as it is."
        )
        self.step, self.attempts, self.waiting_for = BUILD, 0, None

    def ask(self, kind: str, text: str, options: list[str], recommended: str = "", offers: str = "") -> None:
        """`kind`: what has to be done with the answer. `offers`: what a yes accepts, and nothing else."""
        if kind in ("agent", "attempts") and not self.address:  # what is fixed in the main branch only reaches a phase that starts again
            options = [*options, AFRESH]
        self.waiting_for = {"kind": kind, "text": text, "options": options, "recommended": recommended, "offers": offers}

    def opened(self, address: str) -> None:
        self.step, self.address, self.on = OPEN, address, self.commit
        self.attempts, self.note, self.checks = 0, "", ""
        if address not in self.pull_requests:
            self.pull_requests.append(address)

    @property
    def rows(self) -> dict[str, str]:
        """The key of each option, by what goes before it. A number can be the answer to an agent: there, starting again has none."""
        asked = self.waiting_for or {"kind": "", "options": []}
        return {"o escribe:" if asked["kind"] == "agent" and o == AFRESH else f"{n}.": o for n, o in enumerate(asked["options"], 1)}

    @property
    def ways(self) -> str:
        """What the question of now can be answered with, for the person."""
        asked = self.waiting_for or {"kind": "", "recommended": ""}
        kind, options = asked["kind"], list(self.rows.values())
        advised = [(mark, option) for mark, option in self.rows.items() if option == asked["recommended"] and mark[0].isdigit()]
        # It is the order that is copied. The text of an option wins over its number
        example = next((option if option.isdigit() else mark.rstrip(".") for mark, option in advised), "1")
        number = f"el número, como «factory answer {example}»"
        if kind == "agent":
            return f"{number}, o tus palabras" if "1." in self.rows else 'tus palabras, como «factory answer "…"»'
        if kind in FREE:
            return f"{number}, o con tus palabras cómo lo quieres, sin empezar por «no»"
        with_yes = f"{number}. También vale «sí», o «no, …» y cómo lo quieres" if len(options) > 1 else f"{number}, o «sí»"
        return with_yes if YES in options else number

    def answer(self, words: str) -> bool:
        """What a person says to the question. A number, or the text of an option, is that option.

        It says whether to go on: if not, the question stays. What is not clear is refused: guessing would cost an agent, or push something.
        """
        if not (asked := self.waiting_for):
            raise ValueError("there is no question")
        kind, options, said = asked["kind"], asked["options"], words.casefold().strip(" .,;:!¡)")
        chosen = next((o for o in options if TEXTS.get(o, o).casefold().strip(" .") == said), "")
        chosen = chosen or self.rows.get(f"{said}.", "")
        if STAY in options and (chosen == STAY or STAYS.fullmatch(said)):
            return False
        yes = chosen == YES or bool(AGREES.fullmatch(said))
        clear = (
            kind == "agent" or not options or (kind in FREE and not yes and not re.match(r"\d+$|no\b", said))
            or (YES in options and (yes or said == "no" or len(options) > 1 and bool(REFUSES.fullmatch(said))))
        )  # fmt: skip
        if not (chosen or (said and clear)):
            raise Refused(f"No sé qué quieres decir con «{words}», y no hago nada. Contesta con {self.ways}")
        self._do(asked, chosen, TEXTS.get(chosen, chosen) or words, yes)
        return True

    def _do(self, asked: dict[str, Any], chosen: str, words: str, yes: bool) -> None:
        kind = asked["kind"]
        if chosen == AGAIN:
            self.waiting_for, self.attempts = None, 0
        elif kind == "moved":
            self.step, self.waiting_for = BUILD, None  # when it starts, the agent is told
        elif kind == "main":  # the person has changed the plan in the main branch: is it what they want?
            if yes:
                self.fingerprint = asked["offers"] or self.fingerprint
        elif kind == "closed" or chosen == AFRESH:  # the phase starts again from the main branch of now
            self.waiting_for, self.turn, self.base = None, self.turn + 1, ""
            self.asked += [] if chosen else [words]
        elif kind == "late":
            self.step, self.waiting_for = OPEN, None
        elif kind in ACCEPTS and yes:
            self.waiting_for = None
            setattr(self, ACCEPTS[kind], asked["offers"] or self.commit)
        else:  # in one line and with the question apart: an agent may have written it, and it is not the word of the person
            self.commit = "" if kind == "keys" else self.commit  # its message is not kept: it may have the key
            self.rebuild(words if kind == "attempts" else " ".join(f"«{asked['text'].replace('»', '')}» → {words}".split()))

    def data(self) -> dict[str, Any]:
        return asdict(self)


def from_data(data: dict[str, Any]) -> State:
    if data.get("version") != VERSION or data.get("step") not in STEPS:
        raise ValueError("it is from another version")
    if (asked := data.get("waiting_for")) and asked["kind"] != "agent":  # the options were kept by their text before
        asked["options"] = [next((key for key, text in TEXTS.items() if text == o), o) for o in asked["options"]]
    if (old := data.get("result")) and "why" not in old:  # there was no short part before, and each row said how to try it
        new = {"why": "", "checked": "", "undo": UNDO, "complexity": {"level": "", "why": ""}, "diagram": None}
        data = data | {"result": {**old, **new, "changes": [], "steps": [row["how"] for row in old["criteria"]]}}
    return State(**{name: value for name, value in data.items() if name in State.__dataclass_fields__})
