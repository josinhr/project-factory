#!/usr/bin/env python3
"""See the factory work without an account of anything: python3 examples/demo.py

The agent and GitHub are fake, and they are the ones of the tests. The sandbox, Git, the checks and gitleaks are real. Everything
happens in a temporary folder: it does not touch your home, your settings or your timers, and it spends nothing.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from tests.example import NO_SANDBOX, TICK, Example, leaves  # noqa: E402 — it is not installed: it is found from here

# The first time it writes it wrong and says that it is done. The factory sees it, and the second time it is right
WRONG_AND_THEN_RIGHT = "if [ -e hello.txt ]; then echo hello > hello.txt; else echo helo > hello.txt; fi"
LAST = (
    "echo bye > bye.txt; sed -i 's/\\[ \\]/[x]/' openspec/changes/greet/plan.md",
    "mkdir -p openspec/changes/archive; mv openspec/changes/greet openspec/changes/archive/2030-01-02-greet",
    leaves(commit_message="feat: say goodbye"),
)


class Demo(Example):
    said = ""

    def runTest(self) -> None:
        self.agent(WRONG_AND_THEN_RIGHT, TICK, leaves())
        self.show("project")
        self.show("start", "greet")
        self.assertEqual(len(self.asked()), 3, "two that build and one that reviews")
        self.tell("The first agent wrote «helo» and said that it was done. The check did not pass, so another one put it right.")
        self.tell("What the pull request says:")
        print(self.hub()["prs"][-1]["body"])
        self.tell("You merge it on GitHub. A few minutes later, the timer does this by itself:")
        self.merge()
        self.agent(*LAST)
        self.show("run")
        self.tell("You merge the last one:")
        self.merge()
        self.show("run")
        print(self.git("log", "--format=%h %s", "--reverse", "origin/main"))
        for readme in ("README.md", "README.es.md"):  # what they show is what comes out here
            self.assertIn((ROOT / readme).read_text(encoding="utf-8").split("```text\n")[1].split("```")[0], self.said)

    def show(self, *order: str) -> None:
        self.tell(asked := f"$ factory {' '.join(order)}")
        print(answer := self.factory(*order))
        self.said += f"{asked}\n{answer}"

    def tell(self, text: str) -> None:
        print(f"\033[1m{text}\033[0m" if sys.stdout.isatty() else text, flush=True)


if __name__ == "__main__":
    needs = "The example needs bubblewrap 0.11, socat, gitleaks and your systemd session"
    if NO_SANDBOX:
        print(f"{needs}, and here it has not been run:\n{NO_SANDBOX}", file=sys.stderr)
        sys.exit(77)  # the usual code of what could not be tried: `scripts/verify.py` says it, and does not count it as a failure
    if missing := [name for name in ("socat", "gitleaks") if not shutil.which(name)]:
        sys.exit(f"{needs}: {missing[0]} is missing")
    demo = Demo()
    try:
        demo.debug()
    except AssertionError as error:
        sys.exit(f"It has not ended as it should: {error}")
    finally:
        demo.doCleanups()  # the temporary folder
