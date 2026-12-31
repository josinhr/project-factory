"""What a pull request says: short because it is measured, and with nothing that does something when somebody opens it."""

import copy
import random
import re
import signal
import unittest
from dataclasses import asdict
from typing import Any
from unittest import mock

from project_factory.core import state
from project_factory.core.result import ALL, LIMITS, BadResult, measure, read
from project_factory.flow.body import OURS, _block, _table, body
from tests.example import RESULT
from tests.markdown import alive, blocks, without_code

WHO = "Claude Code con Claude Opus 5.6"
NARROW = "\u00a0"  # a space that does not start a list
# The second phase of a library of example that saved its loans in a file, as a person said that they want to read it
LOANS: dict[str, Any] = {
    "version": 1,
    "outcome": "done",
    "why": "De cada lector solo se guardaba el nombre, dentro de su préstamo. No había dónde apuntar su teléfono.",
    "changes": [
        "Cada lector tiene una ficha con nombre y teléfono: `reader add` la crea y `reader show` la enseña.",
        "Quien ya tenía un libro prestado recibe su ficha sola, sin teléfono.",
        "El nombre no se repite: registrar dos veces a «Ana» da un error y no cambia su teléfono.",
    ],
    "criteria": [
        {"text": '`reader add "Ana" "600 123 123"`', "met": True, "before": "No existe: sale la ayuda", "now": "`Registered: Ana`"},
        {"text": '`reader show "Ana"`', "met": True, "before": "No existe: sale la ayuda", "now": "`Ana: 600 123 123`"},
        {"text": '`reader add "Ana" "611 000 000"`', "met": True, "before": "No existe: sale la ayuda", "now": "`Ana: already registered`"},
        {"text": '`lend "Emma" "Austen" "Luis"`', "met": True, "before": "Presta, sin ficha", "now": "Presta y crea la ficha de Luis"},
    ],
    "diagram": {
        "arrows": [
            {"from": "Prestar un libro", "to": "¿Tiene ficha?", "text": ""},
            {"from": "¿Tiene ficha?", "to": "Guardar el préstamo", "text": "Sí"},
            {"from": "¿Tiene ficha?", "to": "Crear la ficha, sin teléfono", "text": "No"},
            {"from": "Crear la ficha, sin teléfono", "to": "Guardar el préstamo", "text": ""},
        ],
        "new": ["¿Tiene ficha?", "Crear la ficha, sin teléfono"],
    },
    "steps": [
        'export PYTHONPATH="$PWD"; cd "$(mktemp -d)"',
        'python3 -m loans.cli reader add "Ana" "600 123 123"',
        'python3 -m loans.cli lend "Emma" "Austen" "Luis"',
        'python3 -m loans.cli reader show "Luis"',
    ],
    "checked": "Pasan las 22 pruebas, 11 de ellas nuevas.",
    "complexity": {"level": "medium", "why": "una tabla nueva en la base de datos."},
    "undo": "Revierte esta PR. Los préstamos siguen; los teléfonos dejan de verse, pero no se borran.",
    "findings": [{"where": "`renew`", "when": "dice «Renewed» aunque nadie tenga ese libro.", "blocks": False}],
    "decisions": ["Un nombre hecho solo de espacios se rechaza como si estuviera vacío."],
    "notes": "",
    "commit_message": "feat: keep the phone of each reader",
    "questions": [],
}
FOUND = [
    {"where": "loans/cli.py:24", "when": "si dos personas registran a «Ana» a la vez, puede perderse un teléfono sin aviso.", "blocks": False, "serious": True},
    {"where": "loans/cli.py:14", "when": "prestar a un lector sin nombre crea una ficha vacía.", "blocks": False, "serious": True},
    {"where": "loans/storage.py:100", "when": "si un `loans.json` antiguo tiene una multa vacía, las órdenes fallan hasta corregirlo.", "blocks": False, "serious": False},
]
TEXT = f"""{OURS}
## 🎯 Por qué

De cada lector solo se guardaba el nombre, dentro de su préstamo. No había dónde apuntar su teléfono.

## 🛠️ Qué cambia

- Cada lector tiene una ficha con nombre y teléfono: `reader add` la crea y `reader show` la enseña.
- Quien ya tenía un libro prestado recibe su ficha sola, sin teléfono.
- El nombre no se repite: registrar dos veces a «Ana» da un error y no cambia su teléfono.

## 📸 Antes y después

| Orden o acción | Antes | Después |
| --- | --- | --- |
| `reader add "Ana" "600 123 123"` | No existe: sale la ayuda | `Registered: Ana` |
| `reader show "Ana"` | No existe: sale la ayuda | `Ana: 600 123 123` |
| `reader add "Ana" "611 000 000"` | No existe: sale la ayuda | `Ana: already registered` |
| `lend "Emma" "Austen" "Luis"` | Presta, sin ficha | Presta y crea la ficha de Luis |

```mermaid
flowchart LR
    n0["Prestar{NARROW}un libro"]
    n1{{"¿Tiene{NARROW}ficha?"}}
    n2["Guardar{NARROW}el préstamo"]
    n3["Crear{NARROW}la ficha, sin teléfono"]
    n0 --> n1
    n1 -->|"Sí"| n2
    n1 -->|"No"| n3
    n3 --> n2
    classDef added fill:#dafbe1,stroke:#1a7f37,color:#0f3d1e
    class n1,n3 added
```

En verde, lo nuevo.

## ✅ Cómo se ha comprobado

- La comprobación del proyecto pasa en una copia limpia y sin red, y otro agente la ha revisado contra el plan.
- Pasan las 22 pruebas, 11 de ellas nuevas.
- **Sin arreglar:** si dos personas registran a «Ana» a la vez, puede perderse un teléfono sin aviso.
- **Sin arreglar:** prestar a un lector sin nombre crea una ficha vacía.

## 🧩 Complejidad

**Nivel:** media · una tabla nueva en la base de datos.

## ↩️ Marcha atrás

Revierte esta PR. Los préstamos siguen; los teléfonos dejan de verse, pero no se borran.

## 🤖 Autoría

Claude Code con Claude Opus 5.6, llevado por project-factory.

<details>
<summary>Más detalle: cómo probarlo, lo que decidió el agente y 2 avisos más</summary>

### Cómo probarlo

Fase 2 de 2 del plan `loans`: Each reader has a phone.

Para tenerla en tu carpeta: `git fetch origin && git switch loans-2 && git pull`. Después, desde esa carpeta:

```bash
export PYTHONPATH="$PWD"; cd "$(mktemp -d)"
python3 -m loans.cli reader add "Ana" "600 123 123"
python3 -m loans.cli lend "Emma" "Austen" "Luis"
python3 -m loans.cli reader show "Luis"
```

### Decisiones que no estaban en el plan

- Un nombre hecho solo de espacios se rechaza como si estuviera vacío.

### Lo que queda, según quien la ha revisado

- loans/cli.py:24: si dos personas registran a «Ana» a la vez, puede perderse un teléfono sin aviso.
- loans/cli.py:14: prestar a un lector sin nombre crea una ficha vacía.
- loans/storage.py:100: si un `loans.json` antiguo tiene una multa vacía, las órdenes fallan hasta corregirlo.

### Lo que queda, según quien la ha hecho

- `renew`: dice «Renewed» aunque nadie tenga ese libro.

### Qué más se ha mirado

- No lleva claves conocidas (gitleaks).
- Con servicios de fuera no se ha probado: los agentes no tienen red.

</details>

{OURS}"""
# What the version before took as good, of that same phase: seven rows like these
BEFORE = [
    {"text": "Se puede registrar a un lector con su nombre y su teléfono, y ver su ficha.", "met": True,
     "before": "El programa no conocía la orden y enseñaba la ayuda, con código de error 2.",
     "now": "Enseña «Registered: Ana» y luego «Ana: 600 123 123».", "how": '(cd "$(mktemp -d)"; reader show "Ana")'},
    {"text": "Registrar otra vez el mismo nombre da un error y no cambia el teléfono guardado.", "met": True,
     "before": "El programa no conocía la orden y enseñaba la ayuda, con código de error 2.",
     "now": "El segundo registro enseña «Ana: already registered», con código de error 1, y la ficha sigue con «600 123 123».",
     "how": "echo ```"},
]  # fmt: skip


def plan(result: dict[str, Any] = LOANS, **changes: Any) -> state.State:
    there = state.State("library", "loans", "f", "b", ["One table", "Each reader has a phone"], 2, commit="c", result=copy.deepcopy(result))
    for name, value in changes.items():
        setattr(there, name, value)
    return there


def parts(text: str) -> tuple[str, str]:
    """What is always seen, and what is in the fold."""
    above, below = text.split("<details>\n")
    return above, below


GITHUB = 65_536  # the letters that it takes in the text of a pull request
IMAGE = "`![x](https://example.com/x.png?d=SECRET)`"
ROW = {"text": "a", "met": True, "before": "b", "now": "c"}
# Each place where an agent, or somebody that it has read, can leave a text: how to put it there
PLACES: dict[str, Any] = {
    "why": lambda text: {"why": text},
    "changes": lambda text: {"changes": [text]},
    "criteria, text": lambda text: {"criteria": [ROW | {"text": text}]},
    "criteria, before": lambda text: {"criteria": [ROW | {"before": text}]},
    "criteria, now": lambda text: {"criteria": [ROW | {"now": text}]},
    "checked": lambda text: {"checked": text},
    "complexity": lambda text: {"complexity": {"level": "low", "why": text}},
    "undo": lambda text: {"undo": text},
    "decisions": lambda text: {"decisions": [text]},
    "notes": lambda text: {"notes": text},
    "findings": lambda text: {"findings": [{"where": text, "when": text, "blocks": False}]},
}


class TestLimits(unittest.TestCase):
    """What an agent sees when it measures its own result."""

    def refuses(self, changes: dict[str, Any], says: str) -> None:
        with self.subTest(says), self.assertRaisesRegex(BadResult, says):
            measure(copy.deepcopy(LOANS) | changes)

    def test_the_example_that_a_person_liked_fits(self) -> None:
        measure(LOANS)

    def test_what_was_sent_before_does_not_fit(self) -> None:
        with self.assertRaises(BadResult) as error:
            measure(LOANS | {"criteria": BEFORE * 4})
        said = str(error.exception)
        self.assertIn("criteria has 8, and the most is 6", said)
        self.assertIn("a text of criteria has 75 letters, and the most is 70: «Se puede registrar a un lector", said, "all of it at once")

    def test_each_one_has_its_limit(self) -> None:
        row, arrow = LOANS["criteria"][0], {"from": "a", "to": "b", "text": ""}
        self.refuses({"why": "x" * 201}, "a text of why has 201 letters, and the most is 200")
        self.refuses({"changes": ["x"] * 6}, "changes has 6, and the most is 5")
        self.refuses({"changes": ["x" * 141]}, "changes has 141 letters")
        for name in ("text", "before", "now"):
            self.refuses({"criteria": [row | {name: "x" * 71}]}, "criteria has 71 letters")
        self.refuses({"checked": "x" * 161}, "checked has 161 letters")
        self.refuses({"complexity": {"level": "low", "why": "x" * 81}}, "complexity has 81 letters")
        self.refuses({"undo": "x" * 201}, "undo has 201 letters")
        self.refuses({"steps": ["x"] * 16}, "steps has 16")
        self.refuses({"diagram": {"arrows": [arrow] * 11, "new": []}}, "diagram has 11")
        self.refuses({"diagram": {"arrows": [arrow | {"to": "x" * 41}], "new": []}}, "diagram has 41 letters")
        full = [{"text": "x" * 70, "met": True, "before": "x" * 70, "now": "x" * 70}] * 6
        self.refuses({"criteria": full}, f"what is always seen has 1[67]\\d\\d letters, and the most is {ALL}")

    def test_what_is_longer_is_cut_where_it_is_seen_and_is_whole_in_the_fold(self) -> None:
        """The work is done, and only a text is left over: it does not cost another agent."""
        long = {name: f"{'ab ' * 80}{name}" for name in ("why", "checked", "undo")}
        rows = [{"text": f"caso {n}", "met": True, "before": "`" + "x " * 40 + "`", "now": "y"} for n in range(8)]
        arrows = [{"from": f"paso {n}", "to": f"paso {n + 1}", "text": ""} for n in range(12)]
        changes = [*["corto"] * 5, "el sexto"]
        more = long | {"changes": changes, "criteria": rows, "diagram": {"arrows": arrows, "new": []}, "complexity": {"level": "low", "why": "z" * 90}}
        result = read(LOANS | more)
        above, below = parts(body(plan(asdict(result)), WHO))
        for text in (*long, "el sexto", "caso 6", "z" * 90, "mermaid"):
            self.assertNotIn(text, above)
            self.assertIn(text, below)
        self.assertEqual((above.count("- corto\n"), above.count("| caso ")), (5, 6))
        self.assertIn("x`… | y |", above, "the code that is cut is still code")
        self.assertLess(len(above), 2000)
        self.assertNotIn("Lo que arriba no cabía", body(plan(), WHO))

    def test_the_longest_one_is_still_short(self) -> None:
        """Also with what comes from the person and from the reviewer, who have no limit."""
        most = LOANS | {"changes": ["x " * 70] * 5, "checked": "x " * 80, "diagram": None}
        long = [f | {"when": "ÿ " * 1000, "serious": True} for f in FOUND]
        measure(most)
        above, below = parts(body(plan(most, findings=long, asked=["ž " * 1000] * 4), WHO))
        self.assertLess(len(above), 3600)
        self.assertEqual((below.count("ÿ"), below.count("ž")), (3000, 4000), "nothing is lost: all of it is below")

    def test_what_a_finished_phase_needs(self) -> None:
        for name in ("why", "checked", "undo", "commit_message"):
            self.refuses({name: " "}, f"done needs .*{name}")
        for name in ("changes", "criteria"):
            self.refuses({name: []}, f"done needs .*{name}")
        self.refuses({"changes": [""]}, "done needs .*changes")
        self.refuses({"complexity": {"level": "", "why": "x"}}, "level has to be low, medium or high")
        odds: tuple[Any, ...] = ("x", {"arrows": [{"from": "a"}], "new": []}, {"arrows": [{"from": "a", "to": "", "text": ""}], "new": []}, {"arrows": []})
        for odd in odds:
            self.refuses({"diagram": odd}, "diagram|arrows|new")
        self.refuses({"diagram": LOANS["diagram"] | {"new": ["Nowhere"]}}, "Nowhere")
        self.assertIsNone(read(LOANS | {"diagram": None}).diagram)
        self.assertIsNone(read(LOANS | {"diagram": {"arrows": [], "new": []}}).diagram)

    def test_a_question_does_not_need_the_rest(self) -> None:
        empty = {name: type(value)() for name, value in LOANS.items() if name not in ("version", "diagram")}
        asks = {"version": 1, "outcome": "needs-human", "diagram": None, "complexity": {"level": "", "why": ""}, "notes": "¿Hola?"}
        self.assertEqual(read(empty | asks).notes, "¿Hola?")

    def test_the_prompt_can_say_them(self) -> None:
        self.assertEqual(set(LIMITS), {"why", "changes", "criteria", "checked", "complexity", "undo", "steps", "diagram"})


class TestText(unittest.TestCase):
    maxDiff = None

    def test_it_is_the_one_that_a_person_liked(self) -> None:
        self.assertEqual(body(plan(findings=FOUND), WHO), TEXT)

    def test_what_the_person_asked_for_is_seen(self) -> None:
        above, below = parts(body(plan(asked=["el aviso, más corto"]), WHO))
        self.assertIn("- **Has pedido o decidido:** el aviso, más corto\n", above)
        self.assertNotIn("más corto", below, "once is enough")
        long = f"«{'¿Hola o buenas? ' * 40}» → Buenas"
        above, below = parts(body(plan(asked=["uno", "dos", "tres", long]), WHO))
        self.assertIn("» → Buenas\n", above, "the answer is not what is cut")
        self.assertNotIn("uno", above)
        for words in ("- uno\n", "- dos\n", "- tres\n", f"- {long}\n"):
            self.assertIn(words, below)

    def test_what_the_reviewer_says_that_is_serious_is_seen(self) -> None:
        many = [FOUND[0] | {"when": f"caso {n}. {'Y sale mal. ' * 40}"} for n in range(5)]
        above, below = parts(body(plan(findings=[*FOUND[2:], *many]), WHO))
        self.assertEqual([n for n in range(5) if f"**Sin arreglar:** caso {n}." in above], [0, 1, 2])
        self.assertNotIn("multa vacía", above)
        self.assertIn("y 4 avisos más</summary>", below, "it says how many more there are")
        for n in range(5):
            self.assertIn(f"- loans/cli.py:24: caso {n}. {'Y sale mal. ' * 40}".strip(), below)

    def test_what_is_not_met_goes_before_what_is_serious_and_does_not_take_its_place(self) -> None:
        unmet = [{"where": f"Requisito {n}", "when": "no se ha podido probar " * 20, "blocks": False, "serious": True, "unmet": True} for n in range(4)]
        above, below = parts(body(plan(findings=[*unmet, *[FOUND[0]] * 4]), WHO))
        self.assertEqual([above.count(f"- **No se cumple:** Requisito {n}: no se") for n in range(4)], [1] * 4, "all of them, and not only three")
        self.assertEqual(above.count("**Sin arreglar:** si dos"), 3)
        self.assertLess(above.index("Requisito 3"), above.index("Sin arreglar"))
        self.assertIn("y 2 avisos más</summary>", below, "one of the reviewer, and one of who has built it")

    def test_the_tests_that_are_not_what_they_were_are_seen(self) -> None:
        gone, cut = [f"tests/test_{n}.py" for n in range(5)], ["tests/`@me`.py"]
        above, below = parts(body(plan(), WHO, gone, cut))
        self.assertIn("\n- **Pruebas borradas:** `tests/test_0.py`, `tests/test_1.py`, `tests/test_2.py` y 2 más\n", above)
        self.assertIn("\n- **Pruebas con líneas quitadas o cambiadas:** ", above)
        self.assertNotIn("@", above)
        for name in gone:
            self.assertIn(f"- `{name}`\n", below)
        self.assertNotIn("Pruebas", body(plan(), WHO))
        self.assertNotIn("### Pruebas", body(plan(), WHO, gone[:3]), "once is enough")

    def test_in_the_fold_it_is_known_which_ones_were_deleted(self) -> None:
        gone, cut = [f"tests/gone_{n}.py" for n in range(4)], [f"tests/cut_{n}.py" for n in range(4)]
        below = parts(body(plan(), WHO, gone, cut))[1]
        for title, files in (("Pruebas borradas", gone), ("Pruebas con líneas quitadas o cambiadas", cut)):
            self.assertIn(f"### {title}\n\n" + "\n".join(f"- `{file}`" for file in files) + "\n\n### ", below)

    def test_a_cut_keeps_what_fits_of_a_very_long_word_and_the_code_apart_from_the_answer(self) -> None:
        self.assertIn(f"a {'x' * 198}…\n", body(plan(LOANS | {"why": "a " + "x" * 300}), WHO))
        asked = f"«¿Usamos `{'orden larga ' * 30}detalle`» → Sí"
        self.assertRegex(body(plan(asked=[asked]), WHO), r"«¿Usamos `[a-z ]+`…`[a-z ]+detalle`» → Sí\n")

    def test_with_nothing_left_it_does_not_say_that_there_is(self) -> None:
        above, below = parts(body(plan(LOANS | {"findings": []}), WHO))
        self.assertNotIn("Sin arreglar", above)
        self.assertIn("Más detalle: cómo probarlo y lo que decidió el agente</summary>", below)
        self.assertIn("Más detalle: cómo probarlo</summary>", body(plan(LOANS | {"findings": [], "decisions": [""]}), WHO))
        self.assertIn("No ha encontrado nada más.", below)
        self.assertNotIn("según quien la ha hecho", below)
        self.assertIn("y 1 aviso más</summary>", body(plan(), WHO))

    def test_a_false_key_is_seen(self) -> None:
        above, below = parts(body(plan(no_keys="c"), WHO))
        self.assertIn("gitleaks avisó de una clave, y dijiste que es de mentira", above)
        self.assertNotIn("No lleva claves", below)

    def test_a_plan_saved_by_the_version_before(self) -> None:
        old = {"outcome": "done", "criteria": BEFORE, "findings": [], "decisions": ["d"], "notes": "n", "commit_message": "feat: x", "questions": []}
        above, below = parts(body(state.from_data(plan(old, findings=[{"where": "a", "when": "b", "blocks": False}]).data()), WHO))
        self.assertIn(f"| {BEFORE[0]['text']} | {BEFORE[0]['before']} | {BEFORE[0]['now']} |", below)
        self.assertIn("| Se puede registrar a un lector con su nombre y su teléfono, y ver su…", above)
        self.assertIn("Revierte esta PR. Si el plan dice algo más en esta fase, eso va antes.", above)
        self.assertIn(f"\n````bash\n{BEFORE[0]['how']}\n{BEFORE[1]['how']}\n````\n", below)
        for title in ("Por qué", "Qué cambia", "Complejidad"):
            self.assertNotIn(title, above, "what it did not say is not made up")
        self.assertEqual(state.from_data(plan().data()).result, LOANS)


class TestTraps(unittest.TestCase):
    """An agent has written each text, and it may have read somewhere what to write."""

    def test_nothing_of_an_agent_is_more_than_text(self) -> None:
        evil = "fixes #3 @someone ![x](https://example.com/x.png) <img src=x> ~~~ &#64;someone www.example.com _https://example.com </details> <!-- x -->"
        row = {"text": evil, "met": True, "before": f"a | b {evil}", "now": evil}
        texts = {name: evil for name in ("why", "checked", "undo", "notes")} | {"changes": [evil], "decisions": [evil], "criteria": [row]}
        found = {"where": evil, "when": evil, "blocks": False, "serious": True}
        texts |= {"complexity": {"level": "low", "why": evil}, "findings": [found], "steps": []}
        said = body(plan(LOANS | texts, findings=[found], asked=[evil], phases=["x", evil]), WHO)
        self.assertEqual(alive(without_code(said)), [])
        for sign in ("@", "![x]", "<img", "https://example", "#3", " ~~~", " &#", " www.", "<!-- x"):
            self.assertNotIn(sign, said)
        self.assertEqual((said.count("<details>"), said.count("</details>"), said.count("a \\| b")), (1, 1, 2), "above, and whole below")

    def test_code_is_the_only_thing_that_it_can_ask_for(self) -> None:
        def why(text: str) -> str:
            return body(plan(LOANS | {"why": text}), WHO).split("\n\n")[1]

        self.assertEqual(why("run `a|b *c*` and *d*"), "run `a|b *c*` and \\*d\\*")
        self.assertEqual(why("one ` alone"), "one \\` alone")
        self.assertEqual(why("``x`` *y*"), "\\``x`\\` \\*y\\*")
        self.assertEqual(why("`<!-- x\n\n# y -->`"), "`‹!-- x # y -->`")
        self.assertIn("| `a\\|b` \\| c |", body(plan(LOANS | {"criteria": [{"text": "`a|b` | c", "met": True, "before": "", "now": ""}]}), WHO))

    def test_an_order_can_be_copied_and_a_formula_is_not_one(self) -> None:
        """Seen in GitHub: inside of code it reads nothing, and out of it «\\$x$» is a formula like «$x$»."""
        text = "`npm i @types/node #3 $HOME` cuesta $10 y $x$, y cierra gh-101 y GH-7"
        said = "`npm i @types/node #3 $HOME` cuesta ＄10 y ＄x＄, y cierra no. 101 y no. 7"
        self.assertIn(f"\n{said}\n", body(plan(LOANS | {"why": text}), WHO))
        row = ROW | {"before": "`grep 'a\\|b' x`", "now": "a\\|b"}
        self.assertIn("| a | `grep 'a\\\\|b' x` | a\\\\\\|b |", body(plan(LOANS | {"criteria": [row]}), WHO), "GitHub shows them as they were")

    def test_nothing_closes_the_block_of_the_orders(self) -> None:
        steps = ["echo 1 < x && cat a@b #3", "```", "`````", "~~~", "</details>", OURS, "cat <<'END'\n``````\nEND"]
        below = parts(body(plan(LOANS | {"steps": steps}), WHO))[1]
        block = below.split("```````bash\n")[1].split("\n```````\n")[0]
        self.assertEqual(block, "\n".join(steps).replace("<!--", "‹!--"), "whole, so that it can be copied, but for the mark of the factory")
        self.assertEqual(body(plan(LOANS | {"steps": steps}), WHO).count(OURS), 2)
        for empty in ([], [""]):
            self.assertNotIn("bash", body(plan(LOANS | {"steps": empty}), WHO))

    def test_the_diagram_is_drawn_by_the_factory(self) -> None:
        """Mermaid also reads links, clicks, settings and HTML, some of them inside of a text with its marks."""
        evil = ('x"] --> y', "```", "%%{init: {}}%%", 'click n0 "https://x"', "<b>x</b>", "a\nb", "#quot; ;", "`md` \\ @{", "end?")
        arrows = [{"from": "start", "to": text, "text": text} for text in evil]
        said = body(plan(LOANS | {"diagram": {"arrows": arrows, "new": [evil[0]]}}), WHO)
        drawn = said.split("```mermaid\n")[1].split("\n```\n")[0].splitlines()
        self.assertEqual(len(drawn), 1 + 10 + 9 + 2, "each thing in its line, and nothing else")
        for line in drawn[1:-2]:
            self.assertRegex(line, r'^    n\d+(\["[^"]*"\]|\{"[^"]*"\}| -->\|"[^"]*"\| n\d+)$')
            self.assertNotRegex(line.split('"')[1], r"[`%{}<>#;\\@\[\]|&]")
        self.assertIn('    n1["x＂］\u00a0--＞ y"]', drawn)
        self.assertIn('    n6["a\u00a0b"]', drawn)
        listed = body(plan(LOANS | {"diagram": {"arrows": [{"from": "1. Read www.x.y", "to": "- Write", "text": ""}], "new": []}}), WHO)
        self.assertIn('["1.\u00a0Read www\u2060.x.y"]', listed, "some versions of Mermaid do not show a list or a link, nor say what it was")
        self.assertNotIn("En verde", listed)
        self.assertEqual(drawn[-1], "    class n1 added")

    def test_a_text_that_does_not_fit_leaves_the_rest_in_its_place(self) -> None:
        old = {"outcome": "done", "criteria": [BEFORE[0] | {"how": "y" * 3900}] * 50, "findings": [], "notes": "`" * 4000, "commit_message": "x"}
        there = plan(old | {"decisions": ["` " * 1900] * 50}, findings=[FOUND[2] | {"when": "z" * 3900}] * 50, asked=["w" * 3900] * 50)
        said = body(state.from_data(there.data()), WHO)
        self.assertLess(len(said), 65_000)
        self.assertEqual(len(re.findall(r"\(Y \d+ más, que no caben\.\)", said)), 5)
        self.assertRegex(said, r"y\n```\n\n\(Y \d+ más, que no caben\.\)\n\n### ", "the block is closed")
        self.assertIn("### Qué más se ha mirado", said)
        self.assertTrue(said.endswith(f"</details>\n\n{OURS}"))


class TestWhatDoesNotFit(unittest.TestCase):
    """What is written for GitHub is never cut: half of a piece of code would be alive. Rows are left out, and it is said."""

    def fine(self, said: str, most: int = GITHUB) -> None:
        text = without_code(said)
        self.assertEqual(alive(text), [], said[-3000:])
        self.assertLess(len(said), most)
        self.assertEqual((said.count(OURS), text.count("<details>"), text.count("</details>")), (2, 1, 1))

    def test_a_long_list_does_not_bring_to_life_what_was_code(self) -> None:
        """The limit of each list was in the letter 9,000 of what was already written, wherever that was."""
        for name in ("changes", "decisions", "findings", "criteria"):
            for before in range(1130, 1200):
                texts = ["a" * 3900, "b" * 3900, "c" * before + IMAGE + "d" * 900]
                rows: dict[str, list[Any]] = {
                    "changes": texts, "decisions": texts,
                    "findings": [{"where": "x", "when": text, "blocks": False} for text in texts],
                    "criteria": [ROW | {"text": text} for text in texts],
                }  # fmt: skip
                with self.subTest(name, before=before):
                    self.fine(body(plan(LOANS | {name: rows[name]}), WHO))

    def test_a_cut_in_any_place_of_a_text_leaves_it_as_text(self) -> None:
        """Above, where each text has its limit, with the image in each place of it."""
        for name, put in PLACES.items():
            _, limit = LIMITS.get(name.split(",")[0], (0, 0))
            for before in range(limit - len(IMAGE) - 2, limit + 2) if limit else ():
                with self.subTest(name, before=before):
                    self.fine(body(plan(LOANS | put("x" * before + IMAGE + " y" * 300)), WHO))
        for before in range(60, 170):
            text = "x" * before + IMAGE + " y" * 300 + "x" * (before % 60) + IMAGE
            found = [{"where": text, "when": text, "blocks": False, "serious": True, "unmet": unmet} for unmet in (True, False)]
            with self.subTest("the reviewer and the person", before=before):
                self.fine(body(plan(findings=found, asked=[text]), WHO, [text], [text]))

    def test_whatever_room_there_is_the_text_fits_in_it(self) -> None:
        """In the fold, with a text that is full of images: one more letter of room each time, and the cut goes through all of one."""
        full = (IMAGE + "x") * 90
        for name in ("changes", "criteria, now", "notes", "decisions", "findings"):
            put = PLACES[name]
            for most in range(7000, 7090):
                with self.subTest(name, most=most), mock.patch("project_factory.flow.body.MOST", most):
                    said = body(plan(LOANS | {"steps": []} | put(full)), WHO)
                    self.fine(said, most)
                    self.assertIn("no cabe", said)

    def test_what_is_left_out_above_is_said_there(self) -> None:
        changes = [f"cambio {n}" for n in range(6)]
        arrows = [{"from": f"paso {n}", "to": f"paso {n + 1}", "text": ""} for n in range(12)]
        more = {"changes": changes, "criteria": [ROW] * 8, "diagram": {"arrows": arrows, "new": []}}
        above, below = parts(body(plan(LOANS | more, asked=list("abcde"), findings=[FOUND[0]] * 5), WHO))
        for text in (
            "- cambio 4\n- y 1 más, en «Más detalle»\n", "| a | b | c |\n\nHay 2 más, en «Más detalle».\n",
            "El diagrama es largo, y está en «Más detalle».\n", "- **Has pedido o decidido:** y 2 más, en «Más detalle»\n",
            "- **Sin arreglar:** y 2 más, en «Más detalle»\n",
        ):  # fmt: skip
            self.assertIn(text, above)
        self.assertIn("cambio 5", below)
        self.assertNotIn("Más detalle", parts(body(plan(findings=FOUND, asked=["a"]), WHO))[0], "if all of it is there, there is nothing to say")

    def test_the_letters_of_all_that_is_seen_have_a_limit(self) -> None:
        """Each text fits, and all of them do not: the last rows of the table give way."""
        rows = [{"text": "x" * 70, "met": True, "before": "y" * 70, "now": f"{n}".ljust(70, "z")} for n in range(6)]
        long = LOANS | {"changes": ["c" * 140] * 5, "criteria": rows, "diagram": None}
        with self.assertRaisesRegex(BadResult, f"the most is {ALL}"):
            measure(long)
        above, below = parts(body(plan(long), WHO))
        shown = above.count("| xxx")
        self.assertIn(f"Hay {6 - shown} más, en «Más detalle».", above)
        self.assertTrue(0 < shown < 6)
        self.assertLessEqual(sum(map(above.count, "cxyz")), ALL)
        self.assertEqual(below.count("| xxx"), 6)

    def test_a_diagram_that_is_measured_as_good_is_seen(self) -> None:
        """Also when all of its steps are new: there is one more than arrows."""
        steps = [f"Paso {n}" for n in range(11)]
        good = LOANS | {"diagram": {"arrows": [{"from": a, "to": b, "text": ""} for a, b in zip(steps, steps[1:], strict=False)], "new": steps}}
        measure(good)
        above, below = parts(body(plan(good), WHO))
        self.assertIn("class n0,n1,n2,n3,n4,n5,n6,n7,n8,n9,n10 added", above)
        self.assertNotIn("mermaid", below)

    def test_an_enormous_diagram_does_not_leave_the_phase_without_its_pull_request(self) -> None:
        arrows = [{"from": f"{n} " + "a" * 600, "to": f"{n + 1} " + "a" * 600, "text": "b" * 700} for n in range(55)]
        said = body(plan(LOANS | {"diagram": {"arrows": arrows, "new": []}}), WHO)
        self.fine(said)
        self.assertIn("(El diagrama no cabe: tiene 55 flechas.)", said)

    def test_very_little_room_still_ends(self) -> None:
        def timeout(_signum: int, _frame: Any) -> None:
            raise TimeoutError("infinite loop")

        previous = signal.signal(signal.SIGALRM, timeout)
        try:
            for part, space in ((_block(["`" * 99 + " echo hi"]), 150), (_block(["echo hi"]), 0), (_table([["a", "b", "c"]]), 10)):
                with self.subTest(space=space):
                    signal.alarm(2)
                    self.assertRegex(part(space), "no cabe", "and what is left out is said")
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)

    def test_whatever_is_left_the_text_is_right(self) -> None:
        """Invented results, the same ones each time. All that an agent, the reviewer, the person and the names of the files can say."""
        bits = (
            "palabra ", "otra ", "ñ", "👩‍💻", " ", "\n", "\n\n# ", "\n- ", "`", "``", "```", "\n```\n", "~~~", "|", "\\", "\\|", "\\`", "*", "_",
            IMAGE, IMAGE[1:], IMAGE[:-1], IMAGE[1:-1], "[a](https://example.com)", "[a][b]", "[b]: https://example.com", "https://example.com",
            "www.example.com", "@someone", "#3", "GH-3", "gh-3", "$x$", "$$", "$`x`$", "<img src=x>", "</details>", "<!--", "-->", "&#64;", OURS, "x" * 90,
        )  # fmt: skip
        dice = random.Random(20301230)  # noqa: S311 — it is not a secret: with the same number, the same results

        def text(most: int = 4000) -> str:
            said, long = "a", dice.choice((1, 30, 80, 150, 210, 900, most))
            while len(said) < long:
                said += dice.choice(bits)
            return said[:long]

        def some(what: Any) -> list[Any]:
            return [what() for _ in range(dice.choice((1, 1, 2, 3, 5, 6, 7, 20, 60)))]

        def found() -> dict[str, Any]:
            return {"where": text(), "when": text(), "blocks": False, "serious": dice.random() < 0.5, "unmet": dice.random() < 0.2}

        for n in range(60):
            arrows = [{"from": text(700), "to": text(700), "text": dice.choice(("", text(700)))} for _ in range(dice.choice((1, 4, 10, 11, 60)))]
            steps = [arrow["from"] for arrow in arrows]
            result: dict[str, Any] = LOANS | {name: text() for name in ("why", "checked", "undo", "notes")} | {
                "changes": some(text), "decisions": some(text), "steps": some(text), "findings": some(found),
                "criteria": some(lambda: {"text": text(), "met": True, "before": text(), "now": text()}),
                "complexity": {"level": "low", "why": text()}, "diagram": dice.choice((None, {"arrows": arrows, "new": steps})),
            }  # fmt: skip
            read(result)  # the factory takes it as good
            files, there = some(lambda: text(300)), plan(result, findings=some(found), asked=some(lambda: text(9000)), phases=["x", text()])
            with self.subTest(n):
                said = body(there, WHO, files, files[:2])
                self.fine(said)
                self.nothing_is_missing_in_silence(said, there)

    def nothing_is_missing_in_silence(self, said: str, there: state.State) -> None:
        above, below = parts(said)
        for title, name, sign in (("🛠️ Qué cambia", "changes", "- "), ("📸 Antes y después", "criteria", "| ")):
            section = above.split(f"## {title}\n\n")[1].split("\n## ")[0]
            shown = section.count(f"\n{sign}") + 1 - 2 * (sign == "| ") if section.startswith(sign) else 0
            left = re.search(r"(?m)^(?:- y|Hay) (\d+) más, en «Más detalle»", section)
            self.assertEqual(shown - (sign == "- " and bool(left)) + int(left[1] if left else 0), len(there.result[name]), section)
        for title, rows in (("Decisiones que no estaban en el plan", there.result["decisions"]), ("Lo que queda, según quien la ha revisado", there.findings)):
            section = below.split(f"### {title}\n\n")[1].split("\n### ")[0]
            left = re.search(r"\n\n\(Y (\d+) más, que no caben\.\)", section)
            self.assertEqual(section.count("\n- ") + 1 + int(left[1] if left else 0), len(rows), section)
        if (diagram := there.result["diagram"]) and len(diagram["arrows"]) > 10:
            self.assertIn("El diagrama es largo, y está en «Más detalle».", above)
            self.assertTrue("mermaid" in [language for language, _ in blocks(below)] or "(El diagrama no cabe" in below)


class TestResultOfTheTests(unittest.TestCase):
    def test_the_false_agent_leaves_a_good_one(self) -> None:
        self.assertEqual(read(RESULT).outcome, "done")


if __name__ == "__main__":
    unittest.main()
