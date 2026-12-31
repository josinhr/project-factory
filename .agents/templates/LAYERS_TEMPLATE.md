# Checks for layers

Two checks that keep the layers of `docs/ARCHITECTURE.md`. Copy the one for your language, change the names, and prove it as `create-rule` says: see it fail, and see it pass. If the project already has a tool for this, such as import-linter or dependency-cruiser, use that one.

## Python: a test without dependencies

Save it with the tests of the project, for example as `tests/test_layers.py`. Change only `SOURCE` and `LAYERS`. A layer is a list of folders or files, so you can protect the core before you move anything.

It reads the imports, and the use of `open`, `input`, `print` and `__import__`. It does not see what a function does with a time or an object that it receives.

```python
"""Each layer only imports what docs/ARCHITECTURE.md allows."""
import ast
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "."  # the folder from which the project imports its own code: "src" if it has one
LAYERS = {
    # files: folders or files, from SOURCE. layers: the other layers that it can import.
    # outside: all that it can import from outside the project. Without it, anything.
    "core": {
        "files": ["shop/core"],
        "layers": [],
        "outside": ["__future__", "collections", "dataclasses", "datetime", "decimal", "enum", "math", "re", "typing"],
    },
    "adapters": {"files": ["shop/adapters"], "layers": ["core"]},
    "entry": {"files": ["shop/__init__.py", "shop/main.py"], "layers": ["core", "adapters"]},
}
TOUCHES_OUTSIDE = {"open", "input", "print", "__import__"}


def layer_of(rel, layers):
    """The layer with the most exact path wins, so a file can be out of the layer of its folder."""
    found = [(len(p), name) for name, layer in layers.items() for p in layer["files"] if rel == p or rel.startswith(f"{p}/")]
    return max(found)[1] if found else None


def imports(path, rel, own):
    """(line, name, path of ours or None) for each thing that a file imports."""
    folder = list(Path(rel).parent.parts)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = folder[: len(folder) - node.level + 1] if node.level else []
            base = ".".join([*base, *([node.module] if node.module else [])])
            # "from shop import core" imports the module shop.core, not only shop
            names = sorted({f"{base}.{alias.name}" if f"{base}.{alias.name}" in own else base for alias in node.names})
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in TOUCHES_OUTSIDE:
            names = [f"{node.func.id}()"]
        else:
            continue
        for name in names:
            yield node.lineno, name, own.get(name)


def problems(source, layers, baseline=()):
    tops = {Path(p).parts[0] for layer in layers.values() for p in layer["files"]}
    if any(top.endswith(".py") for top in tops):  # the code is in the first folder: a new file there needs a layer too
        tops |= {p.name for p in source.glob("*.py")}
    paths = [p for top in sorted(tops) for p in [source / top, *sorted((source / top).rglob("*"))]]
    files = [p.relative_to(source).as_posix() for p in paths if p.suffix == ".py" and p.is_file()]
    own = {}
    for rel in [*(p.relative_to(source).as_posix() for p in paths if p.is_dir()), *files]:  # "import shop" is shop/__init__.py
        own[rel.removesuffix("/__init__.py").removesuffix(".py").replace("/", ".")] = rel
    found, used = [], set()
    for name, layer in layers.items():
        for rel in layer["files"]:
            if not (source / rel).exists():
                found.append(f"{rel} is in the layer {name} and does not exist. What to do: correct LAYERS.")
    for rel in files:
        layer = layer_of(rel, layers)
        if layer is None:
            found.append(f"{rel} has no layer. What to do: add it to one in LAYERS.")
            continue
        rules = layers[layer]
        for line, name, target in imports(source / rel, rel, own):
            if target:
                other = layer_of(target, layers)
                allowed = other == layer or other in rules["layers"]
                what = f"which is of the layer {other}"
            elif name.endswith("()"):
                allowed, what = "outside" not in rules, "which touches the outside"
            else:
                allowed = "outside" not in rules or name.split(".")[0] in rules["outside"]
                what = "which is from outside"
            entry = f"{rel} -> {name}"
            if allowed:
                continue
            used.add(entry)
            if entry not in baseline:
                found.append(
                    f"{rel}:{line} is of the layer {layer} and uses {name}, {what}. "
                    "What to do: let the layer that calls it use that, and pass the result here."
                )
    for entry in sorted(set(baseline) - used):
        found.append(f"{entry} is no longer a problem. What to do: delete it from .harness-baseline.json.")
    return [f"{text} Convention: docs/ARCHITECTURE.md" for text in found]


class TestLayers(unittest.TestCase):
    def test_the_project(self):
        file = ROOT / ".harness-baseline.json"
        baseline = json.loads(file.read_text(encoding="utf-8")).get("layers", []) if file.is_file() else []
        found = problems(ROOT / SOURCE, LAYERS, baseline)
        self.assertFalse(found, "\n" + "\n".join(found))

    def test_the_check_fails_and_passes(self):
        """The proof of this rule, in a small project apart."""
        layers = {"core": {"files": ["app/core"], "layers": [], "outside": ["math"]}, "db": {"files": ["app/db.py"], "layers": ["core"]}}
        with tempfile.TemporaryDirectory() as tmp:
            core, db = Path(tmp, "app/core/prices.py"), Path(tmp, "app/db.py")
            core.parent.mkdir(parents=True)
            db.write_text("import sqlite3\nfrom app.core import prices\n", encoding="utf-8")
            core.write_text("import math\n", encoding="utf-8")
            self.assertEqual(problems(Path(tmp), layers), [])
            for bad in ("import sqlite3", "from app import db", "from .. import db", "from ..db import x", "import app.db", "open('x')"):
                with self.subTest(bad):
                    core.write_text(f"import math\n{bad}\n", encoding="utf-8")
                    found = problems(Path(tmp), layers)
                    self.assertEqual(len(found), 1, found)
                    self.assertIn("app/core/prices.py:2", found[0])
```

## JavaScript and TypeScript: ESLint

Add this block to the list of `eslint.config.js`, after the others. ESLint does not join the options of a rule: if another block already sets one of these three rules for the same files, put them together.

Change `src/core` and `@/core/`, which is the alias of that folder. Inside the core, import with `./` or with the alias. If the core needs a package that is only calculation, add its name: `(?!(\\./|@/core/)(?!.*\\.\\./)|zod$)`.

```js
{
  files: ["src/core/**/*.{js,jsx,ts,tsx}"],
  ignores: ["**/*.test.*"],
  rules: {
    "no-restricted-imports": ["error", {
      patterns: [{
        regex: "^(?!(\\./|@/core/)(?!.*\\.\\./))",
        message: "The core does not import from outside. What to do: let whoever calls it use that, and pass the result here. Convention: docs/ARCHITECTURE.md",
      }],
    }],
    "no-restricted-globals": ["error", ...[
      "window", "document", "navigator", "location", "globalThis", "self", "process", "require",
      "localStorage", "sessionStorage", "indexedDB", "caches", "fetch", "XMLHttpRequest", "WebSocket",
    ].map((name) => ({
      name,
      message: "The core does not touch the browser, the network or the system. What to do: receive it as a parameter. Convention: docs/ARCHITECTURE.md",
    }))],
    "no-restricted-syntax": ["error", {
      selector: "ImportExpression",
      message: "The core does not load code while it runs. What to do: move it to whoever calls it. Convention: docs/ARCHITECTURE.md",
    }],
  },
},
```

To protect the core before moving it to its own folder, name its files. For example, `files: ["src/lib/{prices,taxes}.ts"]` and `regex: "^(?!@/lib/(prices|taxes)$)"`.

For old violations use the list of ESLint: `eslint . --suppress-all` writes `eslint-suppressions.json`. After that, ESLint fails with a new violation, and also if one of the list is no longer there: `eslint . --prune-suppressions` deletes it.
