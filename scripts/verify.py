#!/usr/bin/env python3
"""Everything that has to be right, in one command: GitHub runs it, and whoever ends a piece of work. With --quick, what the hook runs
before each commit: seconds, and without opening a sandbox."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Fixed versions. When you raise one, choose one that is more than a week old.
LINT = (("uvx", "-q", "ruff@0.17.8", "check", "."), ("uvx", "-q", "mypy@2.5.0"))
SPECS = ("sh", "openspec/schemas/rpi/openspec.sh")
TESTS = (sys.executable, "-m", "unittest")
QUICK_TESTS = ("tests.agents.test_claude", "tests.core.test_state", "tests.desktop.test_session", "tests.harness.test_files",
               "tests.test_body", "tests.test_layers", "tests.test_verify")  # fmt: skip
DEMO, NOT_RUN = (sys.executable, "examples/demo.py"), 77  # it cannot run inside of a sandbox, as the one of an agent that works here
CHECKS = (*LINT, DEMO, (*TESTS, "discover", "-q", "-s", "tests", "-t", "."), SPECS)
QUICK = (*LINT, (*TESTS, "-q", *QUICK_TESTS), SPECS)


def main() -> int:
    env = os.environ | {"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    checks = QUICK if sys.argv[1:] == ["--quick"] else CHECKS
    ends = {check: subprocess.run(check, cwd=ROOT, env=env).returncode for check in checks}
    not_run = [check for check, code in ends.items() if check == DEMO and code == NOT_RUN]
    failed = [check for check, code in ends.items() if code and check not in not_run]
    for says, found in (("NOT RUN", not_run), ("FAIL", failed)):
        for check in found:
            print(f"[{says}] {' '.join(check)}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
