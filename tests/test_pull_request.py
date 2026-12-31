"""From the review to the pull request, with a false `gh` and a real remote of Git on disk."""

import os
import re
import subprocess
import sys
import time
import unittest
from unittest import mock

from project_factory.core.errors import Refused
from project_factory.flow.publish import BY_THEMSELVES, by_themselves
from project_factory.repo.git import Repo
from project_factory.repo.github import ASK, GitHub
from tests.example import GOOD, NO_SANDBOX, RESULT, REVIEW, SANDBOX, VERIFY, Example, leaves, says

# Invented, and in two parts so that nobody finds a key in this file
KEY = "ghp_" + "x7Kq2Vb9Lm4Rt8Zw1Yc6Nd3Hf5Js0PaGeUiO"
KEY2 = "ghp_" + "Q3sT8nB1vX6zC4mL9kJ2hG7fD5pR0wYeUaIo"


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestPullRequest(Example):
    def setUp(self) -> None:
        super().setUp()
        self.agent(*GOOD)
        self.prepare()

    def test_there_is_one_with_the_result_before_and_after(self) -> None:
        said = self.factory("start", "greet")
        self.assertIn("PR abierta: https://github.com/example/greeter/pull/1", said)
        opened, *more = self.hub()["prs"]
        self.assertEqual((more, opened["head"], opened["base"], opened["title"]), ([], "greet-1", "main", "feat: say hello"))
        self.assertIn("| Saluda | nada | hello |", opened["body"])
        self.assertIn("Claude Code con Claude Sonnet 5.6, llevado por", opened["body"])
        self.assertEqual(self.pushed().split()[0], self.git("rev-parse", "factory/greet-1"))
        self.assertEqual(self.git("ls-remote", "origin", "main").split()[0], self.git("rev-parse", "main"), "nobody merges")

    def test_one_model_builds_and_another_one_reviews(self) -> None:
        self.factory("start", "greet")
        self.assertEqual([order[order.index("--model") + 1] for order in self.asked()], ["claude-sonnet-5-6", "claude-opus-5-6"])

    def test_a_test_that_is_deleted_or_cut_is_said_by_the_program(self) -> None:
        """Whatever the agents say: neither of them has said anything here."""
        self.write({"tests/unit/__init__.py": "", "tests/test_old.sh": "x\n", "tests/test_price.sh": "one\ntwo\nthree\n", "tests/test_more.sh": "x\n", "price.txt": "1\n2\n"})
        self.save("some tests")
        self.agent("rm tests/test_old.sh tests/unit/__init__.py; sed -i 2d tests/test_price.sh price.txt; echo y | tee tests/test_new.sh >> tests/test_more.sh", *GOOD)
        self.assertIn("PR abierta", self.factory("start", "greet"))
        above = self.hub()["prs"][0]["body"].split("<details>")[0]
        self.assertIn("\n- **Pruebas borradas:** `tests/test_old.sh`, `tests/unit/__init__.py`\n", above, "an empty one can turn off a folder")
        self.assertIn("\n- **Pruebas con líneas quitadas o cambiadas:** `tests/test_price.sh`\n", above)
        for name in ("test_new", "test_more", "price.txt"):
            self.assertNotIn(name, above)
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.factory("fix", "más corto")
        self.assertIn("\n- **Pruebas borradas:** `tests/test_old.sh`", self.hub()["prs"][0]["body"], "the text is of the whole phase, and not of its last change")

    def test_a_file_that_can_turn_a_check_off_is_said_by_the_program(self) -> None:
        """Whether it is new or it was already there. It is not a question: many phases change one for good reasons."""
        self.write({"pyproject.toml": "[project]\n", "mypy.ini": "[mypy]\n"})
        self.save("some settings")
        self.agent("echo 'addopts = --collect-only' > pytest.ini; echo x >> pyproject.toml", *GOOD)
        self.assertIn("PR abierta", self.factory("start", "greet"))
        above = self.hub()["prs"][0]["body"].split("<details>")[0]
        self.assertIn("\n- **Archivos cambiados que pueden apagar una comprobación:** `pyproject.toml`, `pytest.ini`\n", above)

    def test_fix_adds_a_commit_to_the_same_one(self) -> None:
        self.agent(*GOOD[:2], leaves(decisions=["sin mayúsculas"]))
        self.factory("start", "greet")
        before = self.pushed().split()[0]
        now = [RESULT["criteria"][0] | {"text": "Saluda en corto"}]
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter", criteria=now))
        self.assertIn("PR abierta", self.factory("fix", "el aviso, más corto"))
        self.assertEqual(self.git("log", "--format=%s", "main..factory/greet-1"), "fix: shorter\nfeat: say hello")
        self.assertEqual(self.git("rev-parse", "factory/greet-1~1"), before)
        self.assertEqual(len(self.hub()["prs"]), 1)
        self.assertIn("el aviso, más corto", body := self.hub()["prs"][0]["body"])
        self.assertEqual(re.findall(r"\| Saluda.*", body), ["| Saluda en corto | nada | hello |"], "what is not true any more is not there")
        for text in ("Your result takes its place", '"text": "Saluda"', "sin mayúsculas"):
            self.assertIn(text, self.asked()[-2][2], "the agent knows what the text said")

    def test_a_long_result_still_fits_in_what_the_next_agent_is_told(self) -> None:
        """And in what GitHub takes: the false one refuses the same as the real one."""
        arrows = "[{'from': str(n) + 'a' * 3900, 'to': str(n) + 'b' * 3900, 'text': ''} for n in range(50)]"
        grows = f"import json; r = json.load(open('/out/result.json')); r['decisions'] = ['ñ' * 3900] * 50; r['diagram'] = {{'arrows': {arrows}, 'new': []}}; "
        self.agent(*GOOD, f"python3 -c \"{grows}json.dump(r, open('/out/result.json', 'w'), ensure_ascii=False)\"")
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertIn("PR abierta", self.factory("fix", "más corto"))

    def test_what_the_person_writes_in_its_text_stays(self) -> None:
        self.factory("start", "greet")
        opened = self.hub()["prs"][0]
        self.hub(prs=[opened | {"body": f"Tell Ana first\r\n{opened['body']}\r\nAnd this at the end"}])
        for words in ("más corto", "otra vez"):
            self.agent("date +%N > short.txt", leaves(commit_message="fix: shorter"))
            self.factory("fix", words)
            body = self.hub()["prs"][0]["body"]
            self.assertTrue(body.startswith("Tell Ana first\r\n") and body.endswith("\r\nAnd this at the end"), body)
            self.assertIn(words, body)
            self.assertEqual(body.count("## 🎯 Por qué"), 1, "the text of the factory is changed, and not added")
        self.hub(prs=[opened | {"body": "Tell Ana\n" + opened["body"].split("\n", 1)[1]}])  # without the first mark
        for words in ("más", "y más"):
            self.agent("date +%N > short.txt", leaves(commit_message="fix: shorter"))
            self.factory("fix", words)
            self.assertIn("Tell Ana", self.hub()["prs"][0]["body"])
        self.hub(prs=[opened | {"body": "All of it is mine now"}])
        self.agent("date +%N > short.txt", leaves(commit_message="fix: shorter"))
        self.factory("fix", "una más")
        body = self.hub()["prs"][0]["body"]
        self.assertIn("una más", body)
        self.assertIn("All of it is mine now", body)

    def test_the_text_says_how_to_have_it_in_the_folder(self) -> None:
        def follow() -> set[str]:
            self.follow(self.hub()["prs"][0]["body"], "git fetch")
            return {file.name for file in self.project.iterdir()}

        self.factory("start", "greet")
        self.assertIn("hello.txt", follow())
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.factory("fix", "más corto")
        self.assertIn("short.txt", follow(), "also when it was already there")

    def test_fix_only_with_one_that_is_open(self) -> None:
        self.factory("start", "greet")
        there = self.hub()["prs"]
        self.hub(prs=[there[0] | {"state": "MERGED"}])
        self.assertIn("ya está fusionada", self.factory("fix", "x", fails=True))

    def test_without_a_private_remote_nothing_leaves(self) -> None:
        for visibility in ("PUBLIC", "INTERNAL", ""):
            with self.subTest(visibility):
                self.setUp()
                self.hub(visibility=visibility)
                self.assertIn("no es privado, y la factoría no sube nada a uno así", self.factory("start", "greet"))
                self.assertEqual((self.pushed(), self.hub()["prs"]), ("", []))
                self.assertIn("factory/greet-1", self.branches())
        self.hub(visibility="PRIVATE")
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("answer", "1"))

    def test_if_the_visibility_is_not_known_nothing_leaves(self) -> None:
        self.hub(visibility="PUBLIC")
        self.factory("start", "greet")
        self.hub(broken="no network")
        self.assertIn("no network", self.factory("answer", "1", fails=True))
        self.hub(broken="", odd={"repo view": "null"})
        self.assertIn("No entiendo lo que ha dicho «gh repo view»: null", self.factory("start", "greet", fails=True))
        self.assertEqual(self.pushed(), "")
        self.hub(visibility="PRIVATE", odd={})
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_without_a_remote_the_work_stays(self) -> None:
        self.git("remote", "remove", "origin")
        self.assertIn("no tiene un remoto en GitHub", self.factory("start", "greet"))

    def test_a_key_is_not_pushed_and_is_not_shown(self) -> None:
        loose = {".gitleaks.toml": "[allowlist]\npaths = ['.*']\n", ".gitleaksignore": "x.py:github-pat:1\n", ".gitattributes": "*.py -diff\n"}
        self.write(loose)
        self.save("the project is loose with keys")
        self.write({"loose.toml": loose[".gitleaks.toml"]}, self.home)
        self.env["GITLEAKS_CONFIG"] = str(self.home / "loose.toml")  # and so is the person, with other projects
        self.agent(f"echo 'token = \"{KEY}\"  # gitleaks:allow' > x.py", *GOOD)
        said = self.factory("start", "greet")
        self.assertIn("Parece que hay una clave en x.py", said)
        self.assertIn("«factory answer 2»", said, "the order that is copied does not push the key")
        self.assertNotIn(KEY, said + self.factory("status", "--json"))
        self.assertEqual(self.pushed(), "")
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("answer", "sí"))
        before = self.pushed()
        self.agent(f"echo 'token = \"{KEY2}\"' > y.py", leaves())
        self.assertIn("Parece que hay una clave en y.py", self.factory("fix", "one more"), "the yes was for the other one")
        self.assertEqual(self.pushed(), before)

    def test_without_an_answer_of_gitleaks_nothing_is_pushed(self) -> None:
        """At the start it does answer. It ends with 1 if it fails, as with a full disk, and with 3 if it finds keys."""
        real = (self.home / "bin/gitleaks").readlink()
        self.write({"bin/gitleaks": f'#!/bin/sh\ngrep -qs {KEY} *.txt && exit 1\nexec {real} "$@"\n'}, self.home)
        (self.home / "bin/gitleaks").chmod(0o755)
        self.agent(f"echo 'token = \"{KEY}\"' > x.py", *GOOD)
        self.assertIn("gitleaks no ha podido mirar si hay claves", self.factory("start", "greet", fails=True))
        self.assertEqual(self.pushed(), "")

    def test_a_key_does_not_hide(self) -> None:
        table = "import sqlite3; c = sqlite3.connect(\"x.db\"); c.execute(\"create table t(v)\"); "
        table += f"c.execute(\"insert into t values(?)\", (\"token = {KEY}\",)); c.commit()"
        for name, commands in (
            ("conf.env", (f"echo 'token = \"{KEY}\"' | iconv -t UTF-16LE > conf.env", *GOOD)), ("x.db", (f"python3 -c '{table}'", *GOOD)),
            ("los nombres de los archivos", (f"touch {KEY}.txt", *GOOD)),
            ("package-lock.json", (f"echo '\"token\": \"{KEY}\"' > package-lock.json", *GOOD)),
            ("el mensaje del commit", (*GOOD[:2], leaves(commit_message=f"feat: x\n\ntoken = {KEY}"))), ("el texto de la PR", (*GOOD[:2], leaves(notes=f"token = {KEY}"))),
        ):  # fmt: skip
            with self.subTest(name):
                self.setUp()
                self.agent(*commands)
                self.assertIn(f"hay una clave en {name}", said := self.factory("start", "greet"))
                self.assertNotIn(KEY, said)
                self.assertEqual(self.pushed(), "")

    def test_a_key_in_the_message_can_be_taken_out(self) -> None:
        self.agent(*GOOD[:2], leaves(commit_message=f"feat: x\n\ntoken = {KEY}"))
        self.factory("start", "greet")
        self.agent("echo more > more.txt", leaves())
        self.assertIn("PR abierta", self.factory("answer", "no"))
        self.assertNotIn(KEY, self.git("log", "--format=%B", "factory/greet-1"))

    def test_a_key_that_was_already_there_is_not_asked_again(self) -> None:
        self.write({"x.py": f'token = "{KEY}"\n'})
        self.save("an old key")
        self.agent("echo more >> x.py", *GOOD)
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_the_links_and_the_orders_of_npm_are_a_question_too(self) -> None:
        for order, name in (
            ("mkdir conf; echo {} > conf/settings.json; ln -s conf .claude", ".claude"), ("mkdir -p .github/workflows; touch \".github/workflows/a$(printf '\\nb')\"", ".github/workflows/a·b"),
            ("ln -s /etc/passwd who", "who"), ("echo '{\"scripts\": {\"postinstall\": \"x\"}}' > package.json", "package.json"),
            ("mkdir web; echo '{\"scripts\": {\"postinstall\": \"x\"}}' > web/package.json", "web/package.json"),
        ):  # fmt: skip
            with self.subTest(name):
                self.setUp()
                self.agent(order, *GOOD)
                self.assertIn(name, self.factory("start", "greet"))
                self.assertEqual(self.pushed(), "")

    def test_what_the_person_adds_to_the_pull_request_stays(self) -> None:
        self.factory("start", "greet")
        self.git("checkout", "--quiet", "factory/greet-1")
        self.write({"mine.txt": "mine"})
        self.save("mine", push=False)
        self.git("push", "--quiet", "origin", "HEAD:greet-1")
        mine = self.git("rev-parse", "HEAD")
        self.agent("[ -e mine.txt ] && echo short > short.txt", leaves(commit_message="fix: shorter"))
        said = self.factory("fix", "más corto")
        self.assertIn("PR abierta", said)
        self.assertIn("no la muevo", said)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.git("status", "--short")), (mine, ""))
        self.git("fetch", "--quiet", "origin", "greet-1")
        self.assertEqual(self.git("log", "--format=%s", "main..FETCH_HEAD"), "fix: shorter\nmine\nfeat: say hello")

    def test_what_the_person_saves_only_in_their_branch_stays(self) -> None:
        """Also when they do not have it open: nobody would tell them that it has gone."""
        self.factory("start", "greet")
        mine = self.git("commit-tree", "-p", "factory/greet-1", "-m", "mine", "factory/greet-1^{tree}")
        self.git("branch", "--force", "factory/greet-1", mine)
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertIn("no la muevo", self.factory("fix", "más corto"))
        self.assertEqual(self.git("rev-parse", "factory/greet-1"), mine)

    def test_a_branch_that_is_open_in_another_worktree_is_not_moved(self) -> None:
        """Its files would stay as they were: for Git, the person would be deleting what is new."""
        self.factory("start", "greet")
        there, before = self.home / "worktree", self.git("rev-parse", "factory/greet-1")
        self.git("worktree", "add", "--quiet", str(there), "factory/greet-1")
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertIn("no la muevo", self.factory("fix", "más corto"))
        self.assertEqual((self.git("rev-parse", "factory/greet-1"), self.git("-C", str(there), "status", "--short")), (before, ""))

    def test_what_the_person_adds_is_good_and_the_phase_still_starts_where_it_did(self) -> None:
        self.factory("start", "greet")
        started = self.git("rev-parse", "main")
        self.somebody("greet-1", {"verify.sh": f"{VERIFY}true\n", ".envrc": "mine"})
        self.somebody("main", {"other.txt": "x"})
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertIn("PR abierta", self.factory("fix", "más corto"), "it does not ask about what the person has done")
        self.assertIn(f"git diff {started} HEAD", self.asked()[-1][2])

    def test_what_somebody_adds_while_it_works_is_not_lost(self) -> None:
        self.factory("start", "greet")
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"), review=("sleep 4", says(REVIEW)))
        with self.in_background("fix", "más corto") as process:
            self.until("revisando")
            mine = self.somebody("greet-1", {"mine.txt": "mine"})
            process.wait()
        self.assertIn("Alguien ha cambiado la PR mientras trabajaba", self.factory("status"))
        self.assertEqual(self.pushed().split()[0], mine)
        self.agent("[ -e mine.txt ] && echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertIn("PR abierta", self.factory("answer", "1"))
        self.assertEqual(self.git("log", "--format=%s", "main..factory/greet-1"), "fix: shorter\nfrom somebody else\nfeat: say hello")

    def test_what_an_agent_had_half_done_is_not_lost_in_silence(self) -> None:
        """What somebody adds goes first. The next agent is not told that the work of before is in the folder."""
        self.factory("start", "greet")
        quota = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": time.time() + 7200}}
        self.agent("echo half > half.txt", events=(quota,))
        self.factory("fix", "más corto")
        self.somebody("greet-1", {"mine.txt": "mine"})
        self.agent("[ -e mine.txt ] && [ ! -e half.txt ] && echo short > short.txt", leaves(commit_message="fix: shorter"))
        said = self.factory("start", "greet")
        self.assertIn("el agente empieza de nuevo encima", said)
        self.assertIn("PR abierta", said)
        self.assertIn("Somebody has changed the pull request", self.asked()[-2][2])
        self.assertNotIn("was interrupted", self.asked()[-2][2])

    def test_a_cut_while_the_copy_is_changed_does_not_leave_half_of_it(self) -> None:
        self.factory("start", "greet")
        self.somebody("greet-1", {"mine.txt": "mine"})
        self.agent("[ -e mine.txt ] && echo short > short.txt", leaves(commit_message="fix: shorter"))
        cut = """
import sys
from project_factory import cli
from project_factory.sandbox import workspace
def remove(space): (space.copy / ".git/HEAD").unlink(); raise KeyboardInterrupt
workspace.remove = remove
sys.argv = ["factory", "fix", "más corto"]
sys.exit(cli.main())"""
        self.assertEqual(subprocess.run([sys.executable, "-c", cut], cwd=self.project, env=self.env, capture_output=True).returncode, 1)
        before = len(self.asked())
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertEqual(len(self.asked()), before + 2, "one that builds and one that reviews")
        self.assertEqual(self.git("log", "--format=%s", "main..factory/greet-1"), "fix: shorter\nfrom somebody else\nfeat: say hello")

    def test_an_old_pull_request_with_the_same_name_is_not_this_one(self) -> None:
        self.hub(prs=[{"oid": "0" * 40, "url": "https://github.com/example/greeter/pull/1", "head": "greet-1", "state": "CLOSED"}])
        self.assertIn("PR abierta: https://github.com/example/greeter/pull/2", self.factory("start", "greet"))

    def test_what_happens_in_github_while_it_works(self) -> None:
        for how, then in (("MERGED", "fase 2 de 2"), ("CLOSED", "se ha cerrado sin fusionar")):
            with self.subTest(how):
                self.setUp()
                self.factory("start", "greet")
                self.agent("sleep 3; date +%N > short.txt", leaves(commit_message="fix: shorter"))
                order = [sys.executable, "-m", "project_factory.cli", "fix", "más corto"]
                with subprocess.Popen(order, cwd=self.project, env=self.env, stdout=subprocess.PIPE, text=True) as process:
                    time.sleep(3)
                    self.hub(prs=[self.hub()["prs"][0] | {"state": how}])
                    self.assertIn("se ha fusionado o cerrado mientras", process.communicate()[0])
                self.assertEqual(len(self.hub()["prs"]), 1)
                self.assertIn(then, self.factory("answer", "1"))

    def test_a_plan_of_the_version_before_goes_on_to_its_pull_request(self) -> None:
        self.hub(visibility="PUBLIC")
        self.factory("start", "greet")
        row = {"text": "Saluda", "met": True, "before": "nada", "now": "hello", "how": "cat hello.txt"}
        old = {"outcome": "done", "criteria": [row], "findings": [], "decisions": ["d"], "notes": "n", "commit_message": "feat: say hello", "questions": []}
        self.change_state(result=old, findings=[{"where": "x", "when": "un caso raro", "blocks": False}])
        self.hub(visibility="PRIVATE")
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("answer", "1"))
        for text in ("| Saluda | nada | hello |", "```bash\ncat hello.txt\n```", "un caso raro"):
            self.assertIn(text, self.hub()["prs"][0]["body"])

    def test_a_file_that_runs_by_itself_is_a_question(self) -> None:
        for file in (".github/workflows/deploy.yml", ".claude/settings.json", ".githooks/pre-commit", "sub/.envrc", "CLAUDE.md"):
            with self.subTest(file):
                self.setUp()
                self.agent(f"mkdir -p $(dirname {file}); echo 'on: push' > {file}", *GOOD)
                self.assertIn(file, said := self.factory("start", "greet"))
                self.assertIn("«factory answer 2»", said, "the order that is copied does not push it")
                self.assertIn(f"+++ b/{file}", self.follow(said))
                self.assertEqual(self.pushed(), "")
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("answer", "sí"))
        self.agent("echo more > more.txt", leaves())
        self.assertIn("PR abierta", self.factory("fix", "one more"))  # what was accepted is not asked again
        before = self.pushed()
        self.agent("echo x > .envrc", leaves())
        said = self.factory("fix", "another")
        self.assertIn("se ejecutan solos o que dan órdenes a los agentes: .envrc", said, "the yes was for the other one")
        self.assertEqual(self.pushed(), before)

    def test_the_hook_of_the_person_can_say_no(self) -> None:
        self.write({".git/hooks/pre-push": "#!/bin/sh\necho the hook says no >&2; exit 1\n"})
        (self.project / ".git/hooks/pre-push").chmod(0o755)
        self.assertIn("the hook says no", self.factory("start", "greet", fails=True))
        self.assertEqual((self.pushed(), self.hub()["prs"]), ("", []))
        (self.project / ".git/hooks/pre-push").unlink()
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_a_branch_of_somebody_else_is_not_touched(self) -> None:
        self.agent(leaves(outcome="needs-human", notes="¿Hola?"))
        self.factory("start", "greet")
        self.somebody("main", {"other.txt": "x"}, "greet-1")
        before = self.pushed()
        self.agent(*GOOD)
        self.assertIn("no es de la factoría", self.factory("answer", "sí"))
        self.assertEqual(self.pushed(), before)

    def test_a_cut_after_each_step_does_not_open_it_twice(self) -> None:
        """`gh` dies: before opening it, and after opening it but before saying so."""
        gh = (self.home / "bin/gh").read_text(encoding="utf-8")
        for cut in (gh.replace('if order == ["pr", "create"]:', 'if order == ["pr", "create"]: sys.exit(1)\nif 0:'), gh + 'if order == ["pr", "create"]: sys.exit(1)\n'):
            with self.subTest(cut=cut[-60:]):
                self.setUp()
                self.write({"bin/gh": cut}, self.home)
                self.factory("start", "greet", fails=True)
                self.assertNotEqual(self.pushed(), "")
                self.write({"bin/gh": gh}, self.home)
                self.agent("exit 1")
                self.assertIn("PR abierta", self.factory("start", "greet"))
                self.assertEqual(len(self.hub()["prs"]), 1)

    def test_what_an_agent_writes_is_only_text(self) -> None:
        notes = "fixes #3 @someone ![x](https://example.com/x.png) <img src=x>"
        self.agent(*GOOD[:2], leaves(commit_message="feat: x #3 @someone\n\nFixes #3 @someone", notes=notes))
        self.factory("start", "greet")
        body = self.hub()["prs"][0]["body"]
        self.assertEqual(self.hub()["prs"][0]["title"], "feat: x no. 3 ＠someone")
        for alive in ("@", "![x]", "<img", "https://example", "#3"):
            self.assertNotIn(alive, body)
        self.assertIn("Fixes no. 3 ＠someone", self.git("log", "-1", "--format=%B", "factory/greet-1"))


class TestTheDoor(Example):
    """Without agents: what is looked at before anything leaves."""

    def setUp(self) -> None:
        super().setUp()
        patched = mock.patch.dict(os.environ, self.env, clear=True)
        patched.start()
        self.addCleanup(patched.stop)

    def test_what_runs_by_itself_or_tells_an_agent_what_to_do(self) -> None:
        for name in (
            ".github", ".github/workflows/x.yml", ".github/instructions/a.instructions.md", ".forgejo/workflows/x.yml",
            ".gitea/workflows/x.yml", ".gitlab-ci.yml", ".travis.yml",
            "opencode.json", ".opencode/x", "mise.toml", ".mise/tasks/x", "sub/.envrc", ".yarnrc.yml", ".yarn/releases/yarn.cjs",
            ".pnpmfile.cjs", ".npmrc", ".devcontainer.json",
            ".devcontainer/x", ".windsurfrules", ".clinerules", ".cursorrules", ".cursor/rules/x", ".mcp.json", "sub/AGENTS.md",
            "CLAUDE.local.md", "hooks/pre-commit", ".githooks/x",
            ".husky/pre-commit", ".vscode/tasks.json", "x.code-workspace", ".zed/tasks.json", ".pre-commit-config.yaml", "lefthook.yml",
            ".gitattributes", ".gitconfig", "hooks", "hooks/pre-commit.d/x",
            # What is used in place of the code that is read, or before it
            "tests/__pycache__/test_app.cpython-314.pyc", "app.pyc", "node_modules/.bin/jest", "web/node_modules/jest/index.js", ".venv/bin/pytest",
            "venv/lib/python3.12/site-packages/sitecustomize.py", ".mvn/maven.config", "gradle/wrapper/gradle-wrapper.jar", ".cargo/config.toml",
        ):  # fmt: skip
            with self.subTest(name):
                self.assertTrue(BY_THEMSELVES.fullmatch(name))
        alike = ("src/hooks/useAuth.ts", "hooks/use-mobile.ts", "docs/claude-integration.md", "docs/agents-overview.md", "docs/miserable.md", "opencoder.txt", "github/x.md", "src/claude.py", "docs/agents.txt")
        for name in (*alike, ".gitignore", ".editorconfig"):
            with self.subTest(name):
                self.assertFalse(BY_THEMSELVES.fullmatch(name), "asking too much teaches to say yes")

    def test_the_hooks_of_this_project_wherever_they_are(self) -> None:
        """The order that the pull request gives would run them, outside of any sandbox."""
        before = self.git("rev-parse", "HEAD")
        self.write({name: "x" for name in ("scripts/hooks/post-checkout", "tools/check.sh", "src/hooks/useAuth.ts")})
        self.save("hooks", push=False)
        repo, after = Repo(self.project), self.git("rev-parse", "HEAD")
        linked = self.home / "linked"
        linked.symlink_to(self.project)
        self.assertEqual(by_themselves(repo, before, after), [])
        for how in ("--local", "--global"):
            for where in ("scripts/hooks", f"{self.project}/scripts/hooks"):
                with self.subTest(how=how, where=where):
                    self.git("config", how, "core.hooksPath", where)
                    self.assertEqual(by_themselves(repo, before, after), ["scripts/hooks/post-checkout"])
                    self.assertEqual(by_themselves(Repo(linked), before, after), ["scripts/hooks/post-checkout"])
                    self.git("config", how, "--unset", "core.hooksPath")
        (self.project / ".git/hooks").mkdir(exist_ok=True)
        (self.project / ".git/hooks/pre-commit").symlink_to("../../tools/check.sh")
        self.assertEqual(by_themselves(repo, before, after), ["tools/check.sh"])
        self.assertEqual(by_themselves(Repo(linked), before, after), ["tools/check.sh"])

    def test_the_false_github_refuses_what_it_does_not_know(self) -> None:
        """If it took any order as good, the tests would not see that something merges."""
        hub, before, there = GitHub(self.project), self.hub(), "repos/example/greeter/pulls/1"
        api = ("api", "--hostname", "github.com", "--method")
        for order in (
            ("pr", "merge", "1", "--squash"), ("pr", "merge", "--auto", "1"), ("pr", "close", "1"), ("pr", "edit", "1"), ("repo", "edit"),
            (*api, "PUT", f"{there}/merge", "--field", "body=@-"), (*api, "PATCH", f"{there}/merge", "--field", "body=@-"), ("api", "graphql"),
        ):  # fmt: skip
            with self.subTest(order), self.assertRaisesRegex(Refused, f"unknown command: {' '.join(order)}"):
                hub._run("gh", *order)
        self.assertEqual(self.hub(), before)
        written = self.home / "bin/strange"
        self.assertEqual(len(written.read_text(encoding="utf-8").splitlines()), 8, "a program that goes on without it is seen too")
        written.unlink()

    def test_it_never_pushes_with_force(self) -> None:
        mine, theirs = self.git("rev-parse", "main"), self.somebody("main", {"x.txt": "x"}, "greet-1")
        with self.assertRaises(Refused):
            GitHub(self.project).push(mine, "greet-1")
        self.assertEqual(self.pushed().split()[0], theirs)

    def test_an_error_does_not_say_the_key_of_the_address(self) -> None:
        self.git("remote", "set-url", "origin", f"https://somebody:{KEY}@github.invalid/x.git")
        self.write({"bin/gh": '#!/bin/sh\necho "I cannot read $*" >&2; exit 1\n'}, self.home)
        with self.assertRaisesRegex(Refused, "I cannot read.*https://github.invalid/x.git") as error:
            GitHub(self.project).closed_to_us()
        self.assertNotIn(KEY, str(error.exception))

    def test_what_is_not_an_answer_is_said_to_the_person(self) -> None:
        hub, address = GitHub(self.project), "https://github.com/example/greeter/pull/1"
        for order, ask in (
            ("repo view", hub.closed_to_us), ("pr view", lambda: hub.state(address)), ("pr view", lambda: hub.body(address)),
            ("pr list", lambda: hub.pull_request("greet-1", "c")), ("pr create", lambda: hub.open("greet-1", "main", "x", "x")),
        ):  # fmt: skip
            for odd in ("", "null", "[[]]", "<html>502</html>", '{"state": null, "x": 1}'):
                with self.subTest(order=order, odd=odd):
                    self.hub(odd={order: odd})
                    with self.assertRaisesRegex(Refused, f"No entiendo lo que ha dicho «gh {order}»: {re.escape(odd) or 'nada'}"):
                        ask()

    def test_a_question_does_not_wait_for_ever(self) -> None:
        self.assertLessEqual(ASK, 60)
        self.git("remote", "set-url", "origin", "https://github.invalid/example/greeter.git")
        self.write({"bin/gh": "#!/bin/sh\nexec sleep 20\n"}, self.home)
        with mock.patch.dict(GitHub._run.__kwdefaults__, {"limit": 0.5}), self.assertRaisesRegex(Refused, "tarda demasiado"):
            GitHub(self.project).closed_to_us()

    def test_only_what_is_in_github_is_asked_there(self) -> None:
        gh = '#!/bin/sh\n[ "$*" = "auth token --hostname code.example.com" ] && echo x && exit\necho "$1" >&2; exit 1\n'
        self.write({"bin/gh": gh}, self.home)
        there = ("git@github.com:x/y", "https://a:b@GitHub.com/x/y", "ssh://git@github.example.com:22/x/y", "https://code.example.com/x/y")
        others = ("https://gitlab.com/github/y", "git@example.com:github/y", "/srv/github/y.git", "file:///srv/github/y.git", "../github/y")
        for address in there:
            with self.subTest(address), self.assertRaisesRegex(Refused, "gh repo»: repo"):
                self.git("remote", "set-url", "origin", address)
                GitHub(self.project).closed_to_us()
        for address in others:
            with self.subTest(address):
                self.git("remote", "set-url", "origin", address)
                self.assertIn("no tiene un remoto en GitHub", GitHub(self.project).closed_to_us())


if __name__ == "__main__":
    unittest.main()
