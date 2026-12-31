"""Which piece can use which one: cli uses flow, flow uses the pieces, and the pieces use only core."""

import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src/project_factory"


def used_by(code: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.ImportFrom):
            whole = "." * node.level + (node.module or "")
            names |= {f"{whole}.{a.name}" for a in node.names} if whole == "project_factory" else {whole}
        elif isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
    return names


def allowed(piece: str, name: str) -> bool:
    if name.startswith("."):
        return False  # the whole name of the module, so that this check can read it
    if not name.startswith("project_factory."):
        return True
    other = name.split(".")[1]
    if piece == "cli":
        return other == "flow"
    if piece == "flow":
        return other != "cli"
    return other in {"core", piece}


class TestLayers(unittest.TestCase):
    def test_each_piece_uses_only_what_it_can(self) -> None:
        for file in SOURCE.rglob("*.py"):
            piece = file.relative_to(SOURCE).with_suffix("").parts[0]
            for name in used_by(file.read_text(encoding="utf-8")):
                with self.subTest(file=str(file.relative_to(SOURCE)), uses=name):
                    self.assertTrue(allowed(piece, name))

    def test_the_core_opens_nothing_and_starts_nothing(self) -> None:
        for file in (SOURCE / "core").rglob("*.py"):
            code = file.read_text(encoding="utf-8")
            with self.subTest(file=file.name):
                self.assertFalse(used_by(code) & {"os", "io", "pathlib", "shutil", "socket", "subprocess", "tempfile", "urllib.request"})
                self.assertFalse({n.func.id for n in ast.walk(ast.parse(code)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)} & {"open", "exec", "eval", "__import__"})

    def test_it_stays_small(self) -> None:
        lines = sum(len(file.read_text(encoding="utf-8").splitlines()) for file in SOURCE.rglob("*.py"))
        self.assertLessEqual(lines, 3100, "raising the limit is a change that the user approves")

    def test_the_check_sees_what_is_forbidden(self) -> None:
        self.assertFalse(allowed("core", *used_by("from project_factory.flow import run")))
        self.assertFalse(allowed("agents", *used_by("from project_factory import store")))
        self.assertFalse(allowed("cli", *used_by("import project_factory.core.plan")))
        self.assertFalse(allowed("core", *used_by("from . import plan")))
        self.assertTrue(allowed("flow", *used_by("from project_factory import store")))


if __name__ == "__main__":
    unittest.main()
