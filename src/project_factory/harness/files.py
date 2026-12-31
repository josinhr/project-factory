"""The formats of project-harness. Nobody else in this program knows them."""

import hashlib
import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from posixpath import dirname, normpath

CHANGES = "openspec/changes/"
VERIFY = re.compile(r"(?m)^\s*(?:[-*]\s+)?\*\*Verify command:\*\*\s+`([^`]+)`")
PHASE = re.compile(r"## Phase (\d+):\s*(.+)")
# By their name or their folder, as the usual tools look for them, and never a plan or a spec, whatever its name is. `features/` alone is
# not enough: many programs keep there what they do. Nor is «cy»: it is also Welsh
TESTS = re.compile(r"""(?xs) (?!openspec/)(.*/)?(
    ([Tt]ests? | [^/]*[_-]tests? | __tests__ | cypress | e2e | features/(steps|step_definitions))/.*
    | test[_.-][^/]* | tests\.[^/]* | conftest\.py | [^/]*[._-](test|spec)s?\.[^/]* | [^/]*(Test|Spec)s?\.\w+ | [^/]*\.feature
    | [^/]*\.cy\.[jt]sx? )""")
# What says to the usual tools what to check, or which ones they are, by its name. A phase has good reasons to: it is said, and not asked
RULES = re.compile(r"""(?x) (.*/)?( conftest\.py | \.?(pytest|tox|ruff|mypy)\.(ini|toml) | setup\.cfg | pyproject\.toml | pom\.xml
    | \.(flake8|coveragerc|mocharc|eslint|golangci|rspec)[^/]* | (jest|vitest|vite|eslint|playwright|cypress|karma)\.config\.[^/]*
    | tsconfig[^/]*\.json | biome\.jsonc? | phpunit\.[^/]* | (build|settings)\.gradle(\.kts)?
    | (package-lock|npm-shrinkwrap)\.json | pnpm-lock\.yaml | [^/]*\.lockb? )""")
A_TEST = re.compile(r"^test_|[._-](test|spec)s?\.")
BOX = re.compile(r"(?m)^(\s*[-*+] )\[[ xX]\]")
FENCE = re.compile(r" {0,3}(`{3,}(?!.*`)|~{3,})")  # not the code that opens and closes in the same line
GUIDES = tuple(f".agents/skills/{name}/SKILL.md" for name in ("rpi-implement", "rpi-verify", "spec-review", "git-commit"))
PACKAGE = "package.json"
MANIFESTS = (PACKAGE, "composer.json", "deno.json", "deno.jsonc")  # of these, only their `orders`
NODE = (PACKAGE, ".npmrc", ".yarnrc.yml", "bunfig.toml")
STARTS = dict.fromkeys(("npm", "npx", "pnpm", "yarn", "bun"), NODE) | {  # in small letters, and without an ending if it can be any
    "make": ("makefile", "gnumakefile"), "just": ("justfile", ".justfile"), "rake": ("rakefile",), "task": ("taskfile",),
    "tox": ("tox.ini", "tox.toml"), "nox": ("noxfile",), "deno": ("deno.json", "deno.jsonc"), "composer": ("composer.json",),
}  # fmt: skip
OPEN_BOX = re.compile(r"(?m)^\s*[-*+] \[ \]")
# The last three are of Python 3.14: the one of the sandbox may not be this one
STDLIB = sys.stdlib_module_names | {"sitecustomize", "usercustomize", "annotationlib", "compression", "_zstd"}
LINK = "120000"


@dataclass(frozen=True)
class Plan:
    approved: bool
    phases: list[str]
    boxes: list[int]  # how many are left in each phase
    fingerprint: str
    problem: str = ""  # why it cannot be carried, for the person

    @property
    def open_phases(self) -> list[int]:
        """The ones with something to do, from 1."""
        return [n for n, left in enumerate(self.boxes, 1) if left]


def verify_command(agents_md: str) -> str:
    found = VERIFY.search(agents_md)
    return found[1].strip() if found else ""


def find_plan(files: Sequence[str], change: str, read: Callable[[str], str]) -> Plan | None:
    """The plan of a change, open or already archived with its date, among the `files` of a commit."""
    place = re.compile(rf"({re.escape(CHANGES)}(?:archive/\d{{4}}-\d\d-\d\d-)?{re.escape(change)}/)plan\.md")
    folders = [found[1] for file in files if (found := place.fullmatch(file))]
    if len(folders) != 1:  # with two, one could hide what the other one says
        return None
    folder = folders[0]
    specs = {file.removeprefix(folder): read(file) for file in files if file.startswith(f"{folder}specs/")}
    return read_plan(read(f"{folder}plan.md"), specs)


def read_plan(text: str, specs: Mapping[str, str]) -> Plan:
    """`specs`: the text of each spec, by its path inside the change."""
    head, _, body = text.replace("\r\n", "\n").removeprefix("---\n").partition("\n---\n")
    parts = _parts(body)
    phases = [(int(m[1]), m[2].strip(), part, prose) for part, prose, _ in parts if (m := PHASE.match(part))]
    strange = next((part.splitlines()[0] for part, *_ in parts if re.match(r"(?i)##\s*phase", part) and not PHASE.match(part)), "")
    empty = next((title for _, title, _, prose in phases if not BOX.search(prose)), "")
    problem = (
        "hay un bloque de código sin cerrar, y puede esconder fases" if parts[-1][2]
        else "le falta «## Goal», que es lo que se vigila" if not any(part.startswith("## Goal") for part, *_ in parts)
        else f"no entiendo el título «{strange}»: tiene que ser «## Phase 1: Título»" if strange
        else "sus fases no están numeradas desde 1" if [n for n, *_ in phases] != list(range(1, len(phases) + 1)) or not phases
        else f"la fase «{empty}» no tiene casillas" if empty else ""
    )  # fmt: skip
    agreed = "".join(part for part, *_ in parts if PHASE.match(part) or part.startswith("## Goal"))
    agreed = BOX.sub(r"\1[ ]", agreed) + "".join(f"\0{path}\0{specs[path]}" for path in sorted(specs))
    return Plan(
        bool(re.match(r"\d{4}-\d\d-\d\d", _value(head, "approved_at")) and re.search(r"\w", _value(head, "approved_with"))),
        [title for _, title, _, _ in phases],
        [len(OPEN_BOX.findall(prose)) for *_, prose in phases],
        hashlib.sha256(agreed.encode(errors="surrogateescape")).hexdigest(),
        problem,
    )


def _parts(body: str) -> list[tuple[str, str, str]]:
    """Each part with its title, whole and without its blocks of code, and the mark of a block still open.

    Inside a block of code nothing is a title or a box.
    """
    parts: list[tuple[str, str, str]] = []
    whole = prose = fence = ""
    for line in body.splitlines(keepends=True):
        mark = FENCE.match(line)
        if not fence and line.startswith("## "):
            parts.append((whole, prose, ""))
            whole = prose = ""
        whole += line
        if not fence and not mark:
            prose += line
        elif mark and not fence:
            fence = mark[1]
        elif mark and mark[1].startswith(fence) and not line[mark.end() :].strip():
            fence = ""
    return [*parts, (whole, prose, fence)]


def _value(head: str, key: str) -> str:
    """What a line of the front matter says, without quotes. An empty value of YAML is nothing."""
    found = re.search(rf"(?m)^{key}:[ \t]*(.*)$", head)
    value = re.sub(r"(^|\s)#.*$", "", found[1]).strip() if found else ""
    return "" if value.lower() in ("null", "~", "[]", "{}") else value.strip("\"'").strip()


def measures(command: str, tree: Mapping[str, str], read: Callable[[str], str]) -> dict[str, str]:
    """What decides whether the work is right, by file. `tree`: what identifies each file of a commit.

    The command, the files that it names with their neighbours, the ones that its tools look for, and the ones that Python would take
    instead of its own library. The tests of the project are not here: a phase changes them, and it is the reviewer who looks at them.
    """
    words = re.split(r"[\s;&|()'\"=<>]+", command)
    modules = [word.replace(".", "/") for before, word in pairwise(words) if re.fullmatch("-[A-Za-z]*m", before)]
    words += [f"{word}/__main__.py" for before, word in pairwise(words) if "python" in before]
    places = [""]  # where the command may be, or Python look, when it names something
    for folder in ":".join(re.findall(r"(?:\bcd\s+|-C\s+|PYTHONPATH=)['\"]?([^\s;&|'\"]+)", command)).split(":"):
        places += [f"{at}{folder}/" for at in places[:16]]
    named = {normpath(at + word) for at in places for word in words}
    folders = {dirname(x) for at in places for word in words if "/" in normpath(word) and "/" in (x := normpath(at + word)) and x in tree}
    named |= {normpath(f"{at}{name}{end}") for at in places for name in modules for end in (".py", "/__init__.py", "/__main__.py")}
    links = [path for path, blob in tree.items() if blob.startswith(LINK)]
    for _ in range(4):  # one can lead to another one
        named |= {normpath(f"{x}/../{read(x)}{name[len(x) :]}") for name in named for x in links if f"{name}/".startswith(f"{x}/")}
    roots = folders | {dirname(normpath(f"{at}x")) for at in places}
    first = STDLIB | {name.partition("/")[0] for name in modules}
    tools = {file for word in words for file in STARTS.get(word, ())}
    # With a folder that has the name of what it has to do, `make` does nothing
    found = {"AGENTS.md": command} | {f"{x}/": "" for x in named if "make" in words and any(path.startswith(f"{x}/") for path in tree)}
    for path, blob in tree.items():
        folder, _, name = path.rpartition("/")
        at, _, what = (folder if name.startswith("__init__.") else path).rpartition("/")  # for Python, a package is its folder
        if (
            path in named
            or (at in folders and (at == folder or f"{folder}.py" in tree) and not A_TEST.search(name))
            or {what.lower(), re.split("[.,]", what.lower())[0]} & tools
            or (at in roots and what.partition(".")[0] in first and (blob.startswith(LINK) or name.endswith((".py", ".so", ".pyc"))))
        ):
            found[path] = orders(read(path)) if name in MANIFESTS else blob
    return found


def orders(package: str) -> str:
    """Only what `npm run` and the like start, and the libraries that do not come from the registry: a phase can add one of those."""
    try:
        data = json.loads(package)
        kinds = [data.get(key) or {} for key in ("dependencies", "devDependencies", "optionalDependencies", "overrides", "resolutions")]
        own = [f"{name} {at}" for kind in kinds for name, at in kind.items() if re.match("(?!npm:|workspace:|catalog:).*[/:]", str(at))]
        return json.dumps([data.get("scripts") or {}, data.get("tasks") or {}, sorted(own)], sort_keys=True)
    except (ValueError, AttributeError, RecursionError):
        return package
