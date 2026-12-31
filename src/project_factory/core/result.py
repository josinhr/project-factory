"""What an agent leaves when it ends. Without the exact shape, it does not count.

An agent can also run this file in its sandbox: it sees what is wrong, or too long, before it ends. Outside, what is too long is cut.
"""

import json
import sys
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from project_factory.core.text import clean_all, short

OUTCOMES, LEVELS = ("done", "plan-gap", "needs-human"), ("low", "medium", "high")
MANY, LONG = 60, 4000  # of rows, and of letters in each text: a person has to read them
CRITERION = {"text": str, "met": bool, "before": str, "now": str}
ARROW = {"from": str, "to": str, "text": str}
FINDING = {"where": str, "when": str, "blocks": bool}
QUESTION = {"text": str, "options": list, "recommended": str}
# What a pull request always shows, and how to try it: how many, and of how many letters each text. `ALL`: the letters of what is shown
LIMITS = {
    "why": (1, 200), "changes": (5, 140), "criteria": (6, 70), "checked": (1, 160), "complexity": (1, 80), "undo": (1, 200),
    "diagram": (10, 40), "steps": (15, 200),
}  # fmt: skip
ALL = 1500
Rows = dict[str, list[list[str]]]  # each thing of `LIMITS`, as rows of texts


class BadResult(Exception):
    """The file does not have the shape that was asked for."""


@dataclass(frozen=True)
class Result:
    outcome: str
    why: str
    changes: list[str]
    criteria: list[dict[str, Any]]
    diagram: dict[str, Any] | None
    steps: list[str]
    checked: str
    complexity: dict[str, str]
    undo: str
    findings: list[dict[str, Any]]
    decisions: list[str]
    notes: str
    commit_message: str
    questions: list[dict[str, Any]]


def limits() -> str:
    """The same numbers, for the prompt."""
    return "; ".join(f"`{name}`: {f'at most {many}, of ' * (many > 1)}{long}" for name, (many, long) in LIMITS.items())


def read(data: Any) -> Result:
    data = _object(data)
    if data.get("outcome") not in OUTCOMES:
        raise BadResult(f"outcome has to be one of {', '.join(OUTCOMES)}")
    result = Result(
        data["outcome"], _text(data, "why"), _texts(data.get("changes"), "changes"), _rows(data, "criteria", CRITERION),
        _diagram(data.get("diagram")), _texts(data.get("steps"), "steps"), _text(data, "checked"),
        _rows({"complexity": [data.get("complexity")]}, "complexity", {"level": str, "why": str})[0], _text(data, "undo"),
        _rows(data, "findings", FINDING), _texts(data.get("decisions"), "decisions"), _text(data, "notes"),
        _text(data, "commit_message"), _rows(data, "questions", QUESTION),
    )  # fmt: skip
    for question in result.questions:
        _texts(question["options"], "options")
    if result.outcome == "done":
        _finished(result)
    elif not (result.questions or result.notes.strip()):
        raise BadResult(f"{result.outcome} needs a question, or notes that say why")
    return result


def _finished(result: Result) -> None:
    there = rows_of(asdict(result)) | {"commit_message": [[result.commit_message]]}
    needed = ("why", "changes", "criteria", "checked", "undo", "commit_message")
    if empty := [name for name in needed if not "".join(text for row in there[name] for text in row).strip()]:
        raise BadResult(f"done needs {', '.join(empty)}")
    if result.complexity["level"] not in LEVELS:
        raise BadResult(f"the level has to be {', '.join(LEVELS[:-1])} or {LEVELS[-1]}")


def rows_of(result: Mapping[str, Any]) -> Rows:
    return {
        "changes": [[text] for text in result["changes"] if text.strip()],
        "criteria": [[row[cell] for cell in ("text", "before", "now")] for row in result["criteria"]],
        "complexity": [[result["complexity"]["why"]]],
        "diagram": [[arrow[key] for key in ARROW] for arrow in (result["diagram"] or {"arrows": []})["arrows"]],
        "steps": [[text] for text in result["steps"]],
    } | {name: [[result[name]]] for name in ("why", "checked", "undo")}


def fit(rows: Rows) -> Rows:
    """The part that is always seen. If each text fits and all of them do not, the last rows of the table give way. A diagram with
    something less would say another thing: it is there whole, or it is not."""
    seen = {name: [[short(text, long) for text in row] for row in rows[name][:many]] for name, (many, long) in LIMITS.items()}
    while seen["criteria"] and _letters(seen) > ALL:
        seen["criteria"].pop()
    return seen | {"diagram": seen["diagram"] if seen["diagram"] == rows["diagram"] else []}


def _letters(rows: Rows) -> int:
    return sum(len(text) for name in rows if name not in ("diagram", "steps") for row in rows[name] for text in row)


def measure(data: Any) -> None:
    """What an agent asks of its own result. It is short because it is measured, and not because an agent was asked for it."""
    result = read(data)
    if result.outcome == "done" and (long := list(_too_long(rows_of(asdict(result))))[:10]):  # they are corrected in one go
        raise BadResult("; ".join(long))


def _too_long(rows: Rows) -> Iterator[str]:
    for name, (many, long) in LIMITS.items():
        if len(rows[name]) > many:
            yield f"{name} has {len(rows[name])}, and the most is {many}"
        for text in (text for row in rows[name] for text in row if len(text) > long):
            yield f"a text of {name} has {len(text)} letters, and the most is {long}: «{text[:30]}…»"
    if (letters := _letters(rows)) > ALL:
        yield f"what is always seen has {letters} letters, and the most is {ALL}"


def _diagram(data: Any) -> dict[str, Any] | None:
    """Only what goes in it. The factory draws it: what an agent draws could do something when somebody opens the pull request."""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise BadResult("diagram has to be null, or have arrows and new")
    arrows = [{key: row[key] for key in ARROW} for row in _rows(data, "arrows", ARROW)]
    there = {arrow[end].strip() for arrow in arrows for end in ("from", "to")}
    if "" in there or (lost := [name for name in _texts(data.get("new"), "new") if name.strip() not in there]):
        raise BadResult("each arrow of the diagram needs from and to" if "" in there else f"no arrow of the diagram has «{lost[0]}»")
    return {"arrows": arrows, "new": data["new"]} if arrows else None


def read_review(data: Any) -> tuple[bool, list[dict[str, Any]]]:
    """Whether the reviewer sends it back, and what they found."""
    data = _object(data)
    if data.get("verdict") not in ("ok", "back-to-build"):
        raise BadResult("it needs a verdict, ok or back-to-build")
    findings = [  # what is not met goes first
        {"where": c["text"], "when": c["how"], "blocks": False, "serious": True, "unmet": True}
        for c in _rows(data, "criteria", {"text": str, "met": bool, "how": str})
        if not c["met"]
    ]
    # If it forgets to say that something is not serious, it is: throwing its answer away would cost another review
    findings += [f | {"serious": f.get("serious") is not False} for f in _rows(data, "findings", FINDING)]
    blocks = any(f["blocks"] for f in findings)
    if data["verdict"] == "back-to-build" and not blocks:
        raise BadResult("it is sent back without a finding that blocks")
    return blocks, findings


def _object(data: Any) -> dict[str, Any]:
    try:
        data = clean_all(data)
    except RecursionError as error:
        raise BadResult("it is too deep") from error
    if not isinstance(data, dict) or data.get("version") != 1:
        raise BadResult("it is not an object with version 1")
    return data


def _rows(data: dict[str, Any], name: str, shape: Mapping[str, type]) -> list[dict[str, Any]]:
    rows = data.get(name)
    if not isinstance(rows, list) or len(rows) > MANY:
        raise BadResult(f"{name} has to be a list, of at most {MANY}")
    for row in rows:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), kind) for key, kind in shape.items()):
            raise BadResult(f"each one of {name} needs {', '.join(f'{key} ({kind.__name__})' for key, kind in shape.items())}")
        if any(len(value) > LONG for value in row.values() if isinstance(value, str)):
            raise BadResult(f"a text of {name} is longer than {LONG} letters")
    return rows


def _texts(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or len(value) > MANY or any(not isinstance(x, str) or len(x) > LONG for x in value):
        raise BadResult(f"{name} has to be a list of texts, at most {MANY} of {LONG} letters")
    return value


def _text(data: dict[str, Any], name: str) -> str:
    if not isinstance(value := data.get(name), str) or len(value) > LONG:
        raise BadResult(f"{name} has to be a text of at most {LONG} letters")
    return value


if __name__ == "__main__":
    try:
        measure(json.load(sys.stdin))
    except (BadResult, ValueError, RecursionError) as wrong:
        sys.exit(f"It does not count: {wrong}")
    print("It counts")
