"""What runs before each commit is quick, and everything runs on GitHub and at the end."""

import contextlib
import io
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.example import ROOT

VERIFY = runpy.run_path(str(ROOT / "scripts/verify.py"))
FULL = "python3 scripts/verify.py"


def orders(file: str) -> list[str]:
    return [line.strip() for line in (ROOT / file).read_text(encoding="utf-8").splitlines() if FULL in line]


class TestVerify(unittest.TestCase):
    def test_a_commit_only_waits_for_what_is_quick(self) -> None:
        self.assertEqual(orders(".githooks/pre-commit"), [f"{FULL} --quick"])
        self.assertEqual(orders(".github/workflows/check.yml"), [FULL])
        self.assertIn(f"**Verify command:** `{FULL}`", orders("AGENTS.md")[0])

    def test_quick_has_all_that_opens_no_sandbox_and_nothing_else(self) -> None:
        files = {".".join(file.relative_to(ROOT).with_suffix("").parts): file.read_text(encoding="utf-8") for file in (ROOT / "tests").rglob("test_*.py")}
        self.assertEqual(sorted(VERIFY["QUICK_TESTS"]), sorted(name for name, text in files.items() if "NO_" + "SANDBOX" not in text))

    def test_everything_has_what_is_quick(self) -> None:
        for check in VERIFY["QUICK"]:
            self.assertTrue(check in VERIFY["CHECKS"] or "unittest" in check, check)
        self.assertTrue(any("discover" in check for check in VERIFY["CHECKS"]))

    def test_on_github_nothing_is_skipped_in_silence(self) -> None:
        """Without a sandbox, most of the tests do not run: there, that is a failure."""
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "bwrap").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            (Path(folder) / "bwrap").chmod(0o755)
            env = os.environ | {"PATH": f"{folder}:{os.environ['PATH']}", "CI": "true"}
            done = subprocess.run([sys.executable, "-c", "import tests.example"], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("the traps would be skipped here", done.stderr)

    def test_an_example_that_could_not_run_is_said_and_is_not_a_failure(self) -> None:
        """An agent that works on this repository is in a sandbox, where no other one can be opened."""
        demo = (sys.executable, "examples/demo.py")
        for check, code, ends in ((demo, 77, 0), (demo, 1, 1), (("ruff",), 77, 1), (("ruff",), 0, 0)):
            said = io.StringIO()
            with (
                self.subTest(check=check, code=code), mock.patch("subprocess.run", return_value=mock.Mock(returncode=code)),
                mock.patch.dict(VERIFY["main"].__globals__, CHECKS=(check,)), mock.patch.object(sys, "argv", ["verify.py"]),
                contextlib.redirect_stderr(said),
            ):  # fmt: skip
                self.assertEqual(VERIFY["main"](), ends)
                self.assertEqual("[NOT RUN]" in said.getvalue(), (check, code) == (demo, 77))


if __name__ == "__main__":
    unittest.main()
