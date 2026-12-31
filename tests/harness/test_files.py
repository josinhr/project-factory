"""The plans and the rules of project-harness, as this program reads them."""

import json
import unittest

from project_factory.harness import files
from tests.example import PLAN, SPEC

SPECS = {"specs/greet/spec.md": SPEC}


def fingerprint(plan: str = PLAN, specs: dict[str, str] = SPECS) -> str:
    return files.read_plan(plan, specs).fingerprint


class TestPlan(unittest.TestCase):
    def test_what_it_says(self) -> None:
        plan = files.read_plan(PLAN, SPECS)
        self.assertEqual((plan.approved, plan.phases, plan.open_phases), (True, ["It says hello", "It says goodbye"], [1, 2]))
        done = files.read_plan(PLAN.replace("[ ]", "[x]", 2), SPECS)
        self.assertEqual(done.open_phases, [2])

    def test_approved_only_with_both_lines(self) -> None:
        for line in ('approved_at: "2030-01-01T10:00:00Z"', 'approved_with: "yes, go on"'):
            for other in ("", line.partition(":")[0] + ":", *(line.partition(":")[0] + f": {nothing}" for nothing in ('""', "''", "null", "~", "[]", "# pending"))):
                self.assertFalse(files.read_plan(PLAN.replace(line, other), SPECS).approved, other)
        self.assertFalse(files.read_plan(PLAN.replace('approved_with: "yes, go on"\n', "") + '\napproved_with: "me"\n', SPECS).approved)

    def test_the_boxes_and_the_decisions_do_not_change_what_was_agreed(self) -> None:
        self.assertEqual(fingerprint(), fingerprint(PLAN.replace("[ ]", "[x]")))
        self.assertEqual(fingerprint(), fingerprint(PLAN.replace("## Phase 1", "## Decisions\n\n- One more\n\n## Phase 1", 1)))

    def test_the_rest_does(self) -> None:
        for before, after in (("The program greets", "The program sleeps"), ("Write `bye.txt`", "Write nothing"), ("It says hello", "It says no")):
            self.assertNotEqual(fingerprint(), fingerprint(PLAN.replace(before, after)))
        self.assertNotEqual(fingerprint(), fingerprint(specs={"specs/greet/spec.md": SPEC + "x"}))
        self.assertNotEqual(fingerprint(), fingerprint(specs={**SPECS, "specs/more/spec.md": ""}))
        self.assertNotEqual(fingerprint(), fingerprint(specs={}))

    def test_what_cannot_be_carried_says_why(self) -> None:
        self.assertEqual(files.read_plan(PLAN, SPECS).problem, "")
        for before, after, why in (
            ("Phase 2", "Phase 3", "numeradas"), ("## Goal", "## Objetivo", "Goal"), ("## Phase 2:", "## phase 2 -", "## phase 2 -"),
            ("- [ ] Write `bye.txt`\n- [ ] STOP", "Write it", "no tiene casillas"),
            ("- [ ] Write `bye.txt`", "```sh\nls\n\n- [ ] Write `bye.txt`", "sin cerrar"), ("The program greets.", "~~~\n```", "sin cerrar"),
        ):  # fmt: skip
            self.assertIn(why, files.read_plan(PLAN.replace(before, after), SPECS).problem)

    def test_a_block_of_code_has_neither_titles_nor_boxes(self) -> None:
        for fence in ("```", "~~~~"):
            block = f"{fence}markdown\n## Hello\n- [ ] x\n{fence}\n\n"
            plan = PLAN.replace("- [ ] Write `hello.txt`", block + "- [ ] Write `hello.txt`")
            self.assertEqual(files.read_plan(plan, SPECS).boxes, [2, 2])
            self.assertNotEqual(fingerprint(plan), fingerprint(plan.replace("`hello.txt`", "`other.txt`")))
        in_a_line = PLAN.replace("## Phase 2", "```ls``` lists them\n\n## Phase 2")
        self.assertEqual(files.read_plan(in_a_line, SPECS).boxes, [2, 2])
        self.assertEqual(files.read_plan(PLAN.replace("\n", "\r\n"), SPECS).phases, files.read_plan(PLAN, SPECS).phases)

    def test_where_it_is(self) -> None:
        here, archived = "openspec/changes/greet/", "openspec/changes/archive/2030-01-02-greet/"
        for folder in (here, archived):
            there = {f"{folder}plan.md": PLAN, f"{folder}specs/greet/spec.md": SPEC, "openspec/changes/greeting/specs/greet/spec.md": "x"}
            self.assertEqual(files.find_plan([*there], "greet", there.__getitem__), files.read_plan(PLAN, SPECS))
            there[f"{folder}specs/a/spec.md"] = "a"  # what was agreed is the same, in whatever order they come
            plans = [files.find_plan(order, "greet", there.__getitem__) for order in ([*there], [*reversed(there)])]
            self.assertEqual(plans[0], plans[1])
        for others in (("openspec/changes/greeting/", "openspec/changes/archive/greet/"), (here, archived)):
            self.assertIsNone(files.find_plan([f"{folder}plan.md" for folder in others], "greet", str))


class TestMeasures(unittest.TestCase):
    def test_the_files_that_the_command_starts(self) -> None:
        text = {name: name for name in ("scripts/verify.py", "scripts/helper.py", "Makefile", "GNUmakefile", "other.py", "json.py", "web/.npmrc", "app/json.py")}
        text["package.json"] = '{"scripts": {"test": "x"}, "dependencies": {}}'

        def of(command: str) -> set[str]:
            return set(files.measures(command, text, text.__getitem__))

        self.assertEqual(of("python3 ./scripts/verify.py && ruff check"), {"AGENTS.md", "scripts/verify.py", "scripts/helper.py", "json.py"})
        self.assertEqual(of("make test"), {"AGENTS.md", "Makefile", "GNUmakefile", "json.py"})
        self.assertEqual(of("cd web && npm test"), {"AGENTS.md", "package.json", "web/.npmrc", "json.py"})

    def test_the_tests_next_to_the_script_are_not_the_way_of_checking(self) -> None:
        tree = dict.fromkeys(("scripts/verify.py", "scripts/helper.py", "scripts/test_new.py", "scripts/new_test.py", "scripts/new.test.js", "scripts/new.spec.ts", "scripts/latest.py"), "x")
        self.assertEqual(set(files.measures("python3 scripts/verify.py", tree, str)), {"AGENTS.md", "scripts/verify.py", "scripts/helper.py", "scripts/latest.py"})
        self.assertIn("scripts/test_all.py", files.measures("python3 scripts/test_all.py", {"scripts/test_all.py": "x"}, str))

    def asks(self, command: str, change: str, before: tuple[str, ...] = (), blob: str = "x") -> bool:
        """Whether that change is another way of checking."""
        there = dict.fromkeys(before, "a")
        return files.measures(command, there, str) != files.measures(command, there | {change: blob}, str)

    def test_nothing_takes_the_place_of_what_python_starts(self) -> None:
        verify, before = "python3 scripts/verify.py", ("scripts/verify.py", "scripts/helper.py", "app/json.py")
        for change in (
            "scripts/subprocess/__init__.py", "scripts/subprocess.so", "scripts/subprocess.cpython-312-x86_64-linux-gnu.so",
            "scripts/helper/__init__.py", "subprocess/__init__.py", "subprocess.so", "subprocess.pyc", "sitecustomize.py", "annotationlib.py",
        ):  # fmt: skip
            with self.subTest(change):
                self.assertTrue(self.asks(verify, change, before))
        self.assertTrue(self.asks(verify, "subprocess", before, "120000 blob"), "a folder can also be a link")
        for command, change in (
            ("python3 -m pytest", "pytest.py"), ("python3 -Bm pytest", "pytest/__init__.py"), ("PYTHONPATH=src python3 -m unittest", "src/unittest/__init__.py"),
            ("PYTHONPATH='lib:src' python3 -m pytest", "src/pytest.py"), ("cd web && python3 -m unittest", "web/json.py"),
        ):  # fmt: skip
            with self.subTest(command):
                self.assertTrue(self.asks(command, change))

    def test_the_program_that_checks_is_found_however_it_is_named(self) -> None:
        for command, change in (
            ("python3 -m tools.verify", "tools/verify.py"), ("python3 -m tools.verify", "tools/__init__.py"), ("python3 tools/verify", "tools/verify/__main__.py"),
            ("cd backend && sh check.sh", "backend/check.sh"), ("(cd web/app; ./ci/all)", "web/app/ci/all"), ("cd web && sh ../check.sh", "check.sh"),
            ("make --file=ci/check.mk", "ci/check.mk"), ("make -C backend", "backend/Makefile"), ("mypy --config-file=ci/mypy.ini", "ci/mypy.ini"),
            ("uvx tox", "tox.ini"), ("uvx nox", "noxfile.py"), ("rake test", "Rakefile"), ("task check", "Taskfile.yml"), ("just", "justfile"),
            ("make check", "Makefile.sh"), ("make check", "RCS/Makefile,v"), ("make check", "check/notes.txt"), ("make -C api test", "api/test/x.c"),
        ):  # fmt: skip
            with self.subTest(command, change=change):
                self.assertTrue(self.asks(command, change), "the program is the one that decides")
        self.assertTrue(self.asks("python3 tools/verify", "tools/verify/json.py", ("tools/verify/__main__.py",)))
        for link, command in (("check", "sh check"), ("tools", "sh tools/real.sh")):  # one leads to the file, and the other one to its folder
            with self.subTest(link):
                there = {link: "120000 a", "ci/real.sh": "a", "other": "120000 b"}
                reads = {"check": "other", "other": "ci/real.sh", "tools": "ci"}.__getitem__
                changed = there | {"ci/real.sh": "b"}
                self.assertNotEqual(files.measures(command, there, reads), files.measures(command, changed, reads))
        self.assertEqual(files.measures("sh loop", {"loop": "120000 a"}, lambda _: "loop/x")["loop"], "120000 a", "it ends")

    def test_what_a_phase_changes_every_day_is_not_asked(self) -> None:
        """A question that comes in each phase is answered without looking."""
        for command, change, *before in (
            ("python3 scripts/verify.py", "scripts/data/README.md", "scripts/verify.py"), ("python3 scripts/verify.py", "scripts/sub/tool.py", "scripts/verify.py"),
            ("python3 backend/manage.py test", "backend/loans/views.py", "backend/manage.py"), ("cd backend && python3 manage.py test", "backend/urls.py", "backend/manage.py"),
            ("python3 backend/manage.py test", "backend/readers/__init__.py", "backend/manage.py"),
            ("cargo test --manifest-path backend/Cargo.toml", "backend/src/main.rs", "backend/Cargo.toml"),
            ("npm ci && npx tsc -p web/tsconfig.json", "web/src/pages/Home.tsx", "web/tsconfig.json"), ("npm test", "code/train.py"),
            ("npm test", "calendar/migrations/0001_a.py"), ("uv run pytest", "calendar/views.py", "calendar/__init__.py"), ("uv run pytest", "src/types/loan.py"),
            ("pytest --cov=loans", "loans/lend.py", "loans/__init__.py", "loans/__main__.py"), ("python3 -m loans.check", "loans/lend.py", "loans/check.py"),
            ("make check", "check/more.txt", "Makefile", "check/notes.txt"), ("uv run pytest", "pyproject.toml"), ("uv run pytest", "conftest.py"),
        ):  # fmt: skip
            with self.subTest(command, change=change):
                self.assertFalse(self.asks(command, change, tuple(before)))

    def test_a_new_library_is_not_another_way_of_checking(self) -> None:
        def of(package: object) -> dict[str, str]:
            return files.measures("npm test", {"package.json": "x"}, lambda _: json.dumps(package))

        before = of({"scripts": {"test": "x"}, "dependencies": {}})
        self.assertEqual(of({"scripts": {"test": "x"}, "dependencies": {"a": "1"}}), before)
        self.assertNotEqual(of({"scripts": {"test": "true"}}), before)
        same = {"test": "x"}
        self.assertEqual(of({"scripts": same, "devDependencies": {"a": "npm:b@1", "c": "workspace:*", "d": "^2"}, "overrides": {"a": "2"}}), before)
        for at in ("file:./tools/fake", "link:../fake", "git+https://example.com/x.git", "someone/fake", "https://example.com/x.tgz"):
            for where in ("devDependencies", "overrides"):
                with self.subTest(at, where=where):
                    self.assertNotEqual(of({"scripts": same, where: {"jest": at}}), before, "the program that checks could be another one")
        for name, key in (("composer.json", "scripts"), ("deno.json", "tasks")):
            texts = [json.dumps({key: {"test": test}, "imports": {"a": more}}) for test, more in ("xx", "xy", "yy")]
            first, library, other = (files.measures(f"{name.partition('.')[0]} test", {name: "x"}, {name: text}.__getitem__) for text in texts)
            self.assertEqual((first == library, first == other), (True, False), name)

    def test_the_verify_command(self) -> None:
        self.assertEqual(files.verify_command("- **Verify command:** `make test`\n"), "make test")
        self.assertEqual(files.verify_command("**Verify command:** `make test`\n"), "make test")
        self.assertEqual(files.verify_command("nothing"), "")


class TestTests(unittest.TestCase):
    def test_which_files_are_tests(self) -> None:
        for name in (
            "tests/test_loans.py", "tests/data/old.json", "test/x.rb", "src/__tests__/a.js", "Tests/AppTests/A.swift", "test_x.py", "x_test.go",
            "src/a.test.ts", "src/a.spec.tsx", "spec/loan_spec.rb", "src/LoanTest.java", "src/LoanTests.cs", "app/tests.py",
            "cypress/e2e/login.cy.js", "cypress/support/commands.js", "web/e2e/login.ts", "src/a.cy.tsx", "src/LoanSpec.scala", "conftest.py",
            "api/conftest.py", "integration-tests/login.py", "e2e_tests/login.py", "features/login.feature", "features/steps/login.py",
            "features/step_definitions/login.js", "tests/ra\nro.py", "tests/unit/__init__.py",
        ):  # fmt: skip
            with self.subTest(name):
                self.assertTrue(files.TESTS.fullmatch(name))
        for name in ("src/latest.txt", "src/contest.py", "openspec/specs/loans/spec.md", "src/attestation.py", "docs/testing.md", "src/protests/x.py",
                     "src/features/cart/Cart.tsx", "src/inspect.py", "docs/specs.md", "src/legacy.js", "src/e2e.ts",
                     "openspec/changes/add-integration-tests/plan.md", "openspec/specs/e2e/spec.md", "src/features/support/Chat.tsx",
                     "locales/site.cy.json", "src/i18n/messages_cy.properties"):  # fmt: skip
            with self.subTest(name):
                self.assertFalse(files.TESTS.fullmatch(name), "a false warning teaches not to read them")

    def test_which_files_say_what_to_check(self) -> None:
        for name in ("pytest.ini", "tests/conftest.py", "tox.ini", "setup.cfg", "pyproject.toml", "ruff.toml", ".ruff.toml", "mypy.ini", ".mypy.ini", ".flake8",
                     "web/tsconfig.json", "tsconfig.build.json", "jest.config.js", "vitest.config.ts", "eslint.config.mjs", ".eslintrc.json", "pom.xml",
                     "app/build.gradle.kts", "settings.gradle", "phpunit.xml.dist", ".golangci.yml", "package-lock.json",
                     "web/npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "uv.lock", "bun.lockb"):  # fmt: skip
            with self.subTest(name):
                self.assertTrue(files.RULES.fullmatch(name))
        for name in ("src/config.py", "app.config.js", "src/ruff.py", "docs/pytest.md", "package.json", "src/mypy.ini.py", "src/lock.py", "docs/package-lock.md"):
            with self.subTest(name):
                self.assertFalse(files.RULES.fullmatch(name))


if __name__ == "__main__":
    unittest.main()
