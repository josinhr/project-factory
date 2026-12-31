"""What a pull request says, for a person who does not look at the code.

First the short part, with the limits of `core/result.py`. The rest is in one fold, also what did not fit: nothing is left out in silence.

What is already written for GitHub is never cut: half of a piece of code would be alive, and an image in it can send away what an agent
has read. Whole rows are left out and, if not even one fits, its texts are cut before they are written.
"""

import re
from collections.abc import Callable, Iterable, Sequence
from itertools import accumulate
from typing import Any

from project_factory.core.result import fit, rows_of
from project_factory.core.state import State
from project_factory.core.text import names, short
from project_factory.flow.phase import inert

# Around the text of the factory: what is out of them is of the person, and stays
OURS = "<!-- project-factory: lo que escribas fuera de estas dos marcas se queda -->"
MOST = 60_000  # letters of all of it. GitHub takes 65,536, and what the person writes around it needs some
FRAME, NOTE = 2000, 60  # of them: for the titles and the marks and, in a part that does not fit, for saying so
SOME, SHORT = 3, 160  # of what is always seen and nobody measures: what the person asked for, and what is serious for the reviewer
LEVELS = {"low": "baja", "medium": "media", "high": "alta"}
LINK = re.compile(r"(?i)(https?|ftp|www)([:.])")
GREEN = "fill:#dafbe1,stroke:#1a7f37,color:#0f3d1e"
Part = Callable[[int], str]  # it writes itself in at most those letters, and says what it has left out


def body(state: State, who: str, gone: Sequence[str] = (), cut: Sequence[str] = (), rules: Sequence[str] = ()) -> str:
    """`who`: the program and the model that have built it. `gone` and `cut`: the tests that are not there any more, or have lost lines.
    `rules`: the changed files that can turn a check off."""
    result, found = state.result, state.findings
    whole = rows_of(result)
    seen = fit(whole)  # the work is done: what is too long is cut, and costs no agent
    left = {name: len(whole[name]) - len(seen[name]) for name in whole}
    unmet = [short(_finding(f), SHORT) for f in found if f.get("unmet")]
    serious = [short(f["when"], SHORT) for f in found if f.get("serious") and not f.get("unmet")]
    asked = [short(words, SHORT, end=SHORT // 3) for words in state.asked]  # an answer goes after its question
    fake = state.no_keys == state.commit
    level = LEVELS.get(result["complexity"]["level"])
    above = [
        ("🎯 Por qué", _paragraphs(_plain(seen["why"][0][0]), _some(asked[-SOME:], len(asked) - SOME, "**Has pedido o decidido:** "))),
        ("🛠️ Qué cambia", _some([text for text, in seen["changes"]], left["changes"])),
        ("📸 Antes y después", _paragraphs(
            _table(seen["criteria"])(MOST),
            f"Hay {left['criteria']} más, en «Más detalle»." if left["criteria"] else "",
            _diagram(result["diagram"]) if seen["diagram"] else "",
            "El diagrama es largo, y está en «Más detalle»." if left["diagram"] else "",
        )),
        ("✅ Cómo se ha comprobado", "\n".join(filter(None, (
            _some(unmet, 0, "**No se cumple:** "),
            "- La comprobación del proyecto pasa en una copia limpia y sin red, y otro agente la ha revisado contra el plan.",
            _some([text for text, in seen["checked"]], 0),
            f"- **Pruebas borradas:** {_names(gone)}" if gone else "",
            f"- **Pruebas con líneas quitadas o cambiadas:** {_names(cut)}" if cut else "",
            f"- **Archivos cambiados que pueden apagar una comprobación:** {_names(rules)}" if rules else "",
            "- **Ojo:** gitleaks avisó de una clave, y dijiste que es de mentira." if fake else "",
            _some(serious[:SOME], len(serious) - SOME, "**Sin arreglar:** "),
        )))),
        ("🧩 Complejidad", f"**Nivel:** {level} · {_plain(seen['complexity'][0][0])}" if level else ""),
        ("↩️ Marcha atrás", _plain(seen["undo"][0][0])),
        ("🤖 Autoría", f"{_plain(who)}, llevado por project-factory."),
    ]  # fmt: skip
    steps = _block(result["steps"])
    phase = f"Fase {state.phase} de {len(state.phases)} del plan `{state.change}`: {_plain(short(state.phases[state.phase - 1], SHORT))}."
    have_it = f"Para tenerla en tu carpeta: `git fetch origin && git switch {state.branch} && git pull`."
    try_it = _paragraphs(phase, have_it + (" Después, desde esa carpeta:" if steps(MOST) else ""))
    below: list[tuple[str, Part]] = [
        ("Cómo probarlo", lambda _: try_it),
        ("", steps),
        *((f"Lo que arriba no cabía: {title}", show(whole[name])) for name, title, show in WHOLE if seen[name] != whole[name]),
        *([("Lo que arriba no cabía: el diagrama", _drawn(result["diagram"]))] if left["diagram"] else []),
        ("Pruebas borradas", _files(gone)),
        ("Pruebas con líneas quitadas o cambiadas", _files(cut)),
        ("Archivos cambiados que pueden apagar una comprobación", _files(rules)),
        ("Lo que has pedido o decidido", _list(state.asked if asked[-SOME:] != state.asked else [])),
        ("Decisiones que no estaban en el plan", _list(result["decisions"])),
        ("Lo que queda, según quien la ha revisado", _list(map(_finding, found) if found else ["No ha encontrado nada más."])),
        ("Lo que queda, según quien la ha hecho", _list(map(_finding, result["findings"]))),
        ("Notas", _text([[result["notes"]]])),
        ("Qué más se ha mirado", _list([
            "" if fake else "No lleva claves conocidas (gitleaks).",
            "Con servicios de fuera no se ha probado: los agentes no tienen red.",
        ])),
    ]  # fmt: skip
    more = len(found) - len(serious[:SOME]) - len(unmet) + len(result["findings"])
    says = ", lo que decidió el agente" * any(map(str.strip, result["decisions"])) + f", {more} aviso{'s' * (more > 1)} más" * bool(more)
    says = "Más detalle: cómo probarlo" + " y".join(says.rsplit(",", 1))
    first = _titles("##", above)
    rest = _titles("###", _share(below, MOST - FRAME - len(first)))
    return f"{OURS}\n{first}\n<details>\n<summary>{says}</summary>\n\n{rest}\n</details>\n\n{OURS}"


def _share(parts: Sequence[tuple[str, Part]], space: int) -> list[tuple[str, str]]:
    """The only place that says how much each part can take: the short ones go whole, and the long ones share what is left."""
    said = [""] * len(parts)
    shortest = sorted(range(len(parts)), key=lambda n: len(parts[n][1](MOST)))
    for done, n in enumerate(shortest):
        said[n] = parts[n][1](space // (len(parts) - done))
        space -= len(said[n])
    return [(title, text) for (title, _), text in zip(parts, said, strict=True)]


def _titles(marks: str, parts: Iterable[tuple[str, str]]) -> str:
    return "\n".join(f"{f'{marks} {title}' if title else ''}\n\n{text}\n".lstrip("\n") for title, text in parts if text)


def _paragraphs(*parts: str) -> str:
    return "\n\n".join(filter(None, parts))


def _rows(rows: Sequence[Sequence[str]], write: Callable[[Sequence[str]], str], before: str = "", after: str = "") -> Part:
    """Rows of texts, and how one of them is written."""

    def part(space: int) -> str:
        lines = [write(row) for row in rows]
        ends = [len(before + after) + end for end in accumulate(len(line) + 1 for line in lines)]
        if not lines or ends[-1] <= space:
            return before + "\n".join(lines) + after if lines else ""
        most = space = space - NOTE
        kept = lines[: sum(end <= space for end in ends)]
        while not kept and most > 0:  # the first one alone does not fit
            line = write([short(text, most) for text in rows[0]])
            kept, most = [line] if len(before + line + after) <= space else [], most // 2
        left = len(rows) - len(kept)
        text = before + "\n".join(kept) + after if kept else ""
        return _paragraphs(text, f"(Y {left} más, que no caben.)" if left else "(Sigue, pero no cabe.)")

    return part


def _list(texts: Iterable[str]) -> Part:
    return _rows([[text] for text in texts if text.strip()], lambda row: f"- {_plain(row[0])}")


def _text(rows: Sequence[Sequence[str]]) -> Part:
    return _rows([row for row in rows if row[0].strip()], lambda row: _plain(row[0]))


def _table(rows: Sequence[Sequence[str]]) -> Part:
    title = "| Orden o acción | Antes | Después |\n| --- | --- | --- |\n"
    return _rows(rows, lambda row: f"| {' | '.join(_plain(text, in_table=True) for text in row)} |", title)


def _block(steps: Sequence[str]) -> Part:
    """As they were written, so that they can be copied. Nothing in them closes the block: its marks are longer than any that they have.
    No order needs a hundred of those signs, and the marks would take all the room."""
    steps = [re.sub("`{100,}", "`" * 99, step.replace("<!--", "‹!--")) for step in steps] if "".join(steps).strip() else []
    marks = "`" * max(3, 1 + max(map(len, re.findall("`*", "\n".join(steps)))))
    return _rows([[step] for step in steps], lambda row: row[0], f"{marks}bash\n", f"\n{marks}")


def _drawn(diagram: dict[str, Any]) -> Part:
    text = _diagram(diagram)
    return lambda space: text if len(text) <= space else f"(El diagrama no cabe: tiene {len(diagram['arrows'])} flechas.)"


# What is always seen, with its title and how it is written when it goes whole in the fold
WHOLE: tuple[tuple[str, str, Callable[[list[list[str]]], Part]], ...] = (
    ("why", "por qué", _text), ("changes", "qué cambia", lambda rows: _list(text for text, in rows)),
    ("criteria", "antes y después", _table), ("checked", "cómo se ha comprobado", _text),
    ("complexity", "complejidad", _text), ("undo", "marcha atrás", _text),
)  # fmt: skip


def _some(rows: Sequence[str], left: int, before: str = "") -> str:
    """The ones that are always seen, and how many more there are in the fold."""
    rows = [*filter(str.strip, rows), *([f"y {left} más, en «Más detalle»"] if left > 0 else [])]
    return "\n".join(f"- {before}{_plain(row)}" for row in rows)


def _names(files: Sequence[str]) -> str:
    more = f" y {len(files) - SOME} más" if len(files) > SOME else ""
    return ", ".join(_plain(f"`{short(names([file]), SHORT)}`") for file in files[:SOME]) + more


def _files(files: Sequence[str]) -> Part:
    """All of them, if above there is not room for all."""
    said = [names([file]) for file in files]
    return _list(f"`{file}`" for file in said if len(said) > SOME or max(map(len, said)) > SHORT)


def _finding(found: dict[str, Any]) -> str:
    return f"{found['where']}: {found['when']}"


def _plain(text: str, in_table: bool = False) -> str:
    """Only text, and code between backticks: an agent wrote it, and an image or a name with «@» would do something when somebody opens
    the pull request. In a table, a «|» would open another cell, also inside of code."""
    parts = re.split(r"`([^`]+)`", " ".join(text.replace("<", "‹").split()))
    bar = "\\|" if in_table else "|"
    return "".join(f"`{part.replace('|', bar)}`" if n % 2 else _escaped(part) for n, part in enumerate(parts))


def _escaped(text: str) -> str:
    """For what is out of code: inside, GitHub reads nothing, and an order has to be copied as it is. A «\\» does not stop its formulas."""
    text = re.sub(r"([\\`*_\[\]<>|!#~&])", r"\\\1", inert(text).replace("$", "＄"))
    return LINK.sub(r"\1\\\2", text)


def _diagram(data: dict[str, Any]) -> str:
    """Mermaid takes links, orders and settings, also from inside of a text: here each text loses the signs that they need."""
    arrows = [{key: _label(text) for key, text in arrow.items()} for arrow in data["arrows"]]
    ids = {name: f"n{n}" for n, name in enumerate(dict.fromkeys(arrow[end] for arrow in arrows for end in ("from", "to")))}
    new = [ids[name] for name in dict.fromkeys(map(_label, data["new"]))]
    lines = [
        "flowchart LR",
        *(f'{ids[name]}{{"{name}"}}' if name.endswith("?") else f'{ids[name]}["{name}"]' for name in ids),
        *(f"{ids[a['from']]} -->{'|' * bool(a['text'])}{a['text'] and chr(34) + a['text'] + chr(34) + '|'} {ids[a['to']]}" for a in arrows),
        *([f"classDef added {GREEN}", f"class {','.join(new)} added"] if new else []),
    ]
    return "```mermaid\n" + "\n    ".join(lines) + "\n```" + ("\n\nEn verde, lo nuevo." if new else "")


def _label(text: str) -> str:
    """Each sign that is not of an ordinary phrase becomes the wide one that looks the same. Some versions of Mermaid put a notice in the
    place of what looks like a list or a link: the first space is one that starts no list, and a mark that is not seen cuts the link."""
    text = LINK.sub("\\1\u2060\\2", " ".join(text.split()).replace(" ", "\u00a0", 1))
    return re.sub(r"[!-~]", lambda c: c[0] if c[0].isalnum() or c[0] in ".,:?!()'+-/=" else chr(ord(c[0]) + 0xFEE0), text)
