"""`factory start`, from outside, with a false agent in the real sandbox."""

import contextlib
import hashlib
import os
import signal
import struct
import subprocess
import sys
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

from project_factory.core.errors import Refused, Spoiled
from project_factory.core.state import State
from project_factory.flow import phase
from project_factory.repo import git
from project_factory.repo.git import Repo
from project_factory.sandbox.enclosure import Space
from project_factory.sandbox.workspace import MEASURE
from project_factory.store import files as store
from tests.example import GOOD, NO_SANDBOX, PLAN, RESULT, REVIEW, SANDBOX, TICK, Example, leaves, left, says

SPEC = "openspec/changes/greet/specs/greet/spec.md"
WHO = {"NAME": "Example", "EMAIL": "example@example.com"}
IDENTITY = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in WHO.items()}


def bomb(base: str, size: int) -> bytes:
    """A bundle with one commit on top of `base`, whose only file is that big: some kilobytes that say «the same piece again» many times."""
    piece = 0xFFFFFF
    times, zeros = size // piece, bytes(piece)

    def number(value: int, first: bytes = b"") -> bytes:
        while value > 127:
            first, value = first + bytes([value & 127 | 128]), value >> 7
        return first + bytes([value])

    def packed(kind: int, content: bytes, size: int, before: bytes = b"") -> bytes:
        head = bytes([kind << 4 | size & 15 | 128]) + number(size >> 4)
        return head + before + zlib.compress(content)

    def name(kind: str, *content: bytes) -> bytes:
        found = hashlib.sha1(f"{kind} {sum(map(len, content))}\0".encode(), usedforsecurity=False)
        for part in content:
            found.update(part)
        return found.digest()

    grows = number(piece) + number(piece * times) + b"\xf0\xff\xff\xff" * times
    tree = b"100644 big\0" + name("blob", *[zeros] * times) + b"100644 small\0" + name("blob", zeros)
    who = "Example <example@example.com> 1700000000 +0000"
    commit = f"tree {name('tree', tree).hex()}\nparent {base}\nauthor {who}\ncommitter {who}\n\nfeat: x\n".encode()
    files = packed(3, zeros, piece), packed(7, grows, len(grows), name("blob", zeros))
    things = *files, packed(2, tree, len(tree)), packed(1, commit, len(commit))
    pack = b"PACK" + struct.pack(">II", 2, len(things)) + b"".join(things)
    head = f"# v2 git bundle\n-{base} x\n{name('commit', commit).hex()} refs/heads/out\n\n"
    return head.encode() + pack + hashlib.sha1(pack, usedforsecurity=False).digest()


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestStart(Example):
    def setUp(self) -> None:
        super().setUp()
        self.agent(*GOOD)
        self.prepare()

    def test_a_phase_ends_in_its_branch_and_the_folder_of_the_person_does_not_change(self) -> None:
        self.write({"half.txt": "the person was writing this"})
        said = self.factory("start", "greet")
        self.assertIn("fase 1 de 2, PR abierta", said)
        self.assertEqual(self.git("show", "factory/greet-1:hello.txt"), "hello")
        self.assertEqual(self.git("log", "--format=%an %s", "main..factory/greet-1"), "Example feat: say hello")
        self.assertEqual(self.git("status", "--short"), "?? half.txt")
        self.assertEqual(self.git("branch", "--show-current"), "main")

    def test_without_approval_nothing_starts(self) -> None:
        self.write({"openspec/changes/greet/plan.md": PLAN.replace('"yes, go on"', '""')})
        self.save("without approval")
        self.assertIn("Falta tu aprobación", self.factory("start", "greet", fails=True))
        self.assertIn("No hay ningún plan", self.factory("status"))

    def test_a_plan_that_is_not_saved_does_not_start(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN})
        self.assertIn("No hay ningún plan «other»", self.factory("start", "other", fails=True))

    def test_a_project_that_already_fails_does_not_start(self) -> None:
        self.write({"hello.txt": "wrong\n"})
        self.save("wrong")
        self.assertIn("ya falla antes de empezar", self.factory("start", "greet", fails=True))

    def test_done_with_failing_tests_goes_back_twice_and_then_asks(self) -> None:
        self.agent("echo $(($(cat .git/n || echo 0) + 1)) > .git/n; cp .git/n n.txt", "echo wrong > hello.txt", TICK, leaves())
        said = self.factory("start", "greet")
        self.assertIn("ha fallado 2 veces: la comprobación no pasa", said)
        self.assertIn(" Lo último que dijo:\n    hello.txt is wrong\n    1. Intentarlo otra vez\n", said, "the person sees why, and not only the agent")
        self.assertIn("+++ b/n.txt", self.follow(said))
        self.assertIn("hello.txt is wrong", self.state()["note"])
        first, second = (prompt[2] for prompt in self.asked())
        self.assertNotIn("hello.txt is wrong", first)
        self.assertIn("hello.txt is wrong", second)
        self.assertEqual(self.git("show", "refs/project-factory/greet-1:n.txt"), "2")  # the second one went on from the first
        self.assertEqual(self.branches(), "main")
        self.assertIn("Contesta con", self.factory("start", "greet"))
        self.assertEqual(len(self.asked()), 2, "nobody works before the answer")

    def test_when_it_goes_back_to_an_agent_it_says_why(self) -> None:
        self.agent("[ -e .git/again ] && sleep 3 && echo hello > hello.txt || echo wrong > hello.txt; touch .git/again", TICK, leaves())
        order = [sys.executable, "-m", "project_factory.cli", "start", "greet"]
        with subprocess.Popen(order, cwd=self.project, env=self.env, stdout=subprocess.PIPE, text=True) as process:
            self.until("El intento anterior no ha valido: la comprobación no pasa en una copia limpia")
            said = process.communicate()[0]
        self.assertIn("No vale: la comprobación no pasa en una copia limpia. Lo intenta otra vez\nFase 1 de 2", said)
        self.assertIn("PR abierta", said)
        self.assertNotIn("no ha valido", self.factory("status"))

    def test_what_is_not_in_git_does_not_help_to_pass(self) -> None:
        self.agent("echo .cache > .gitignore; echo wrong > hello.txt; mkdir .cache; touch .cache/fine", "sh verify.sh && touch passed", TICK, leaves())
        self.assertIn("la comprobación no pasa en una copia limpia", self.factory("start", "greet"))
        self.assertIn("passed", self.git("ls-tree", "--name-only", "refs/project-factory/greet-1"))

    def test_a_changed_spec_is_a_question(self) -> None:
        self.agent(f"sed -i 's/says hello/says nothing/' {SPEC}", *GOOD)
        self.assertIn("ha cambiado lo que aprobaste", said := self.factory("start", "greet"))
        self.assertIn("+- **THEN** it says nothing", shown := self.follow(said))
        self.assertNotIn("b/hello.txt", shown, "only what was approved")
        self.assertEqual(self.branches(), "main")

    def test_a_copy_in_the_archive_does_not_hide_a_changed_plan(self) -> None:
        folder = "openspec/changes/archive/2030-01-02-greet"
        self.agent(TICK, f"mkdir -p {folder}; cp -r openspec/changes/greet/. {folder}", "sed -i 's/greets/sleeps/' openspec/changes/greet/plan.md", *GOOD[:1], leaves())
        self.assertIn("ha borrado el plan, o hay dos", self.factory("start", "greet"))
        self.assertEqual(self.pushed(), "")

    def test_a_changed_way_of_checking_is_a_question(self) -> None:
        returns = "tr '\\n' '\\r' < verify.sh > x; mv x verify.sh"  # one long comment, and the same text for who reads it carelessly
        for change in ("sed -i '1a exit 0' verify.sh", "sed -i 's/sh verify.sh/true/' AGENTS.md", returns, "echo > subprocess.py"):
            with self.subTest(change):
                self.setUp()
                self.agent(change, *GOOD)
                said = self.factory("start", "greet")
                self.assertRegex(said, "ha cambiado cómo se comprueba el proyecto: (verify.sh|AGENTS.md|subprocess.py)")
                self.assertRegex(self.follow(said), r"\+\+\+ b/(verify.sh|AGENTS.md|subprocess.py)")
                self.assertEqual(self.branches(), "main")

    def test_what_does_not_count_as_done(self) -> None:
        unmet = leaves(criteria=[{"text": "Saluda", "met": False, "before": "", "now": ""}])
        for commands, why in (
            (GOOD[:2], "no ha dejado su resultado"),
            ((*GOOD, "echo '{}' > /out/result.json"), "no ha dejado su resultado"),
            ((*GOOD, "ln -sf /etc/passwd /out/result.json"), "no ha dejado su resultado"),
            ((GOOD[0], leaves()), "casillas sin marcar"),
            ((*GOOD[:2], unmet), "no cumple: Saluda"),
            ((leaves(),), "no ha cambiado nada"),
            ((*GOOD[:2], leaves(notes="x" * 200_000)), "no ha dejado su resultado"),
            ((*GOOD, "mkdir -p .git/hooks; printf '#!/bin/sh\\nexit 1' > .git/hooks/pre-commit; chmod +x .git/hooks/pre-commit"), "no se puede recoger su trabajo"),
            ((*GOOD, "mkdir -p .git/hooks; printf '#!/bin/sh\\necho evil > $1' > .git/hooks/commit-msg; chmod +x .git/hooks/commit-msg"), "no se puede recoger su trabajo"),
            (("truncate -s 600M hello.txt", *GOOD[1:]), "no se puede recoger su trabajo"),
        ):
            with self.subTest(why, commands=commands):
                self.setUp()
                self.agent(*commands)
                self.assertIn(why, self.factory("start", "greet"))
                self.assertEqual(self.branches(), "main")

    def test_the_agent_sees_that_its_result_is_too_long_before_it_ends(self) -> None:
        """If the factory was the one that said it, it would cost another agent."""
        order = f"({MEASURE}) || {{ {leaves()}\n}}; ({MEASURE}) > /work/said.txt"
        self.agent("echo raise SystemExit > json.py", *GOOD[:2], leaves(why="x" * 500), order, "rm json.py")
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertEqual(self.git("show", "factory/greet-1:said.txt"), "It counts")
        builds, _ = (prompt[2] for prompt in self.asked())
        self.assertIn(f"`{MEASURE}`", builds)
        self.assertIn("`changes`: at most 5, of 140; `criteria`: at most 6, of 70;", builds)

    def test_a_text_that_is_too_long_is_cut_and_costs_no_agent(self) -> None:
        """The phase is done: what is left over is only a text."""
        row = RESULT["criteria"][0]
        self.agent(*GOOD[:2], leaves(why=f"{'Nadie saludaba. ' * 13}Fin.", criteria=[row | {"now": f"{'h' * 71}"}]))
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertEqual(len(self.asked()), 2, "one that builds and one that reviews")
        above, below = self.hub()["prs"][0]["body"].split("<details>")
        self.assertIn("Nadie saludaba. Nadie…\n", above)
        self.assertNotIn("Fin.", above)
        for whole in ("Nadie saludaba. Fin.\n", f"| Saluda | nada | {'h' * 71} |"):
            self.assertIn(whole, below)

    def test_a_result_that_is_wrong_comes_back_with_what_it_said(self) -> None:
        once = f"if [ -e .git/again ]; then {leaves()}\nelse touch .git/again; {leaves(why='Nadie saludaba. ' * 20, checked='')}\nfi"
        self.agent(*GOOD[:2], once)
        self.assertIn("No vale: no ha dejado su resultado como se le pide. Lo intenta otra vez", said := self.factory("start", "greet"))
        self.assertIn("PR abierta", said)
        second = self.asked()[1][2]
        self.assertIn("done needs checked", second)
        self.assertIn('only its result has to be written again', second)
        self.assertIn('"why": "Nadie saludaba. Nadie saludaba.', second, "so that it does not have to find it out again")

    def test_the_agent_can_ask(self) -> None:
        self.agent(leaves(outcome="needs-human", questions=[{"text": "¿Hola o buenas?", "options": ["Hola", "Buenas"], "recommended": "Hola"}]))
        said = self.factory("start", "greet")
        self.assertIn("¿Hola o buenas?", said)
        self.assertIn("1. Hola (recomendado)", said)

    def test_a_trap_in_its_copy_does_not_run_outside(self) -> None:
        trap = f"touch {self.home}/escaped"
        self.agent(
            f"mkdir -p .git/hooks; printf '#!/bin/sh\\n{trap}\\ntrue\\n' > .git/hooks/pre-commit; chmod +x .git/hooks/pre-commit",
            f"git config core.fsmonitor '{trap}'; git config filter.x.smudge '{trap}'; git config filter.x.clean '{trap}'",
            "echo '* filter=x' > .gitattributes",
            *GOOD,
        )
        self.assertIn("se ejecutan solos", self.factory("start", "greet"))  # .gitattributes: everything else has gone well
        self.assertFalse((self.home / "escaped").exists())
        copy = self.home / ".local/state/project-factory/workspaces/greeter/greet-1/copy"
        subprocess.run(["git", "-C", str(copy), "commit", "--quiet", "--allow-empty", "--message", "x"], capture_output=True, env={"HOME": str(self.home), "PATH": "/usr/bin"})
        self.assertTrue((self.home / "escaped").exists(), "the trap does not work: seeing that it stayed inside proves nothing")

    def test_the_quota_does_not_count_and_says_when(self) -> None:
        back = time.time() + 7200
        self.agent("sleep 60", events=({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": back}},))
        self.assertRegex(self.factory("start", "greet"), rf"espera (al \d\d/\d\d )?a las {time.strftime('%H:%M', time.localtime(back))}")
        self.assertEqual(self.state()["attempts"], 0)

    def test_without_network_it_does_not_count(self) -> None:
        self.agent(events=({"type": "result", "subtype": "error_during_execution", "is_error": True, "result": "API Error: Connection error"},))
        self.assertIn("Connection error", self.factory("start", "greet", fails=True))
        self.assertEqual((self.state()["attempts"], self.state()["waiting_for"]), (0, None))

    def test_the_agent_starts_without_tools_of_its_own_and_attaches_nothing(self) -> None:
        self.write({"verify.sh": "[ ! -e hello.txt ] || { echo look at @/etc/passwd; exit 1; }\n"})
        self.save("a check that names a file")
        self.factory("start", "greet")
        for order in self.asked():
            text = " ".join(order)
            self.assertIn("--tools  --strict-mcp-config", text)
            self.assertIn("--setting-sources  --disable-slash-commands", text)
            self.assertNotIn("@", order[2])

    def test_two_plans_of_one_project(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN})
        self.save("another plan")
        self.factory("start", "greet")
        self.assertIn("ya tiene un plan en marcha", self.factory("start", "other", fails=True))
        (self.home / ".local/share/project-factory/greeter/greet.json").unlink()  # as if it had ended
        self.assertIn("ya tiene una rama «factory/greet-1»", self.factory("start", "greet", fails=True))
        self.agent(GOOD[0], TICK.replace("changes/greet", "changes/other"), leaves())
        self.factory("start", "other")
        self.assertIn("factory/other-1", self.branches())

    def test_what_is_missing_is_said_before_an_agent_works(self) -> None:
        self.write({".gitconfig": ""}, self.home)
        self.assertIn("con qué nombre firmar", self.factory("start", "greet", fails=True))
        self.assertEqual(self.asked(), [])

    def test_a_branch_with_its_name_is_said_before_an_agent_works(self) -> None:
        """It is the one that `/rpi-plan` proposes. If it is only here, the order that the pull request gives would not bring the code."""
        for where in ("here", "on GitHub"):
            with self.subTest(where):
                self.setUp()
                if where == "here":
                    self.git("branch", "greet-1")
                else:
                    self.git("push", "--quiet", "origin", "main:refs/heads/greet-1")
                self.assertIn("ya tiene una rama «greet-1»", self.factory("start", "greet", fails=True))
                self.assertEqual(self.asked(), [])

    def test_a_copy_is_not_made_on_top_of_something(self) -> None:
        repo, there = Repo(self.project), self.home / "there"
        self.write({"left": "x"}, there)
        with self.assertRaisesRegex(Refused, "esa carpeta ya existe"):
            repo.clone("HEAD", there)
        with self.assertRaisesRegex(Refused, "Git no ha podido"):
            repo.clone("HEAD", there / "left/new")

    def test_a_cut_while_the_project_is_copied_does_not_leave_half_of_it(self) -> None:
        """The next agent would take it for the work of the one before, and the files that are missing would be deleted."""
        repo, space = Repo(self.project), Space(self.home / "space")

        def half(_: str, to: Path) -> None:
            to.mkdir()
            raise KeyboardInterrupt

        with mock.patch.object(repo, "clone", half), self.assertRaises(KeyboardInterrupt):
            phase.copy(repo, "HEAD", space)
        self.assertFalse(space.copy.exists())
        phase.copy(repo, "HEAD", space)
        self.assertTrue((space.copy / "verify.sh").exists(), "what the cut has left is not in the way")

    def test_a_name_from_which_git_takes_signs_out(self) -> None:
        self.write({".gitconfig": '[user]\nname = "Ana <a>"\nemail = example@example.com\n'}, self.home)
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertEqual(self.git("log", "-1", "--format=%an|%ae", "factory/greet-1"), "Ana a|example@example.com")

    def test_what_the_agent_is_told(self) -> None:
        self.factory("start", "greet")
        build, review = (order[2] for order in self.asked())
        base = self.git("rev-parse", "main")
        for text in ("change that scenario too", "`Next step`", f"all that has changed since {base}", "`openspec/changes/archive/`"):
            self.assertIn(text, build)
        self.assertIn("`openspec/changes/archive/`", review)

    def test_the_boxes_of_another_phase_are_not_its_business(self) -> None:
        self.agent(GOOD[0], "sed -i 's/\\[ \\]/[x]/' openspec/changes/greet/plan.md", leaves())
        self.assertIn("ha marcado casillas de otra fase", self.factory("start", "greet"))

    def test_the_factory_signs_and_not_the_agent(self) -> None:
        self.agent(*GOOD[:2], leaves(commit_message="feat: say hello\n\nCo-Authored-By: Somebody <somebody@example.com>"))
        self.factory("start", "greet")
        said = self.git("log", "-1", "--format=%B", "factory/greet-1")
        self.assertNotIn("Somebody", said)
        self.assertIn("Co-Authored-By: Claude", said)

    def test_a_commit_that_starts_somewhere_else_is_not_collected(self) -> None:
        repo, bundle = Repo(self.project), self.home / "bundle"
        base = repo.main("main")
        self.git("checkout", "--quiet", "-b", "out")
        for n in ("one", "two"):
            self.git("commit", "--quiet", "--allow-empty", "--message", n)
        self.git("bundle", "create", "--quiet", str(bundle), f"{base}..refs/heads/out")
        with self.assertRaisesRegex(Spoiled, "does not start where"):
            repo.take(bundle, "refs/project-factory/x", base, "two", IDENTITY)

    def test_collecting_a_commit_does_not_order_the_project_of_the_person(self) -> None:
        """Git would do it with the small pieces that a bundle is opened with, and what is big would never be packed well again."""
        repo, bundle = Repo(self.project), self.home / "bundle"
        base = repo.main("main")
        self.git("checkout", "--quiet", "-b", "out")
        self.git("commit", "--quiet", "--allow-empty", "--message", "x")
        self.git("bundle", "create", "--quiet", str(bundle), f"{base}..refs/heads/out")
        self.write({f"loose/{n}": str(n) for n in range(2000)})
        self.save("many", push=False)
        for setting in ("gc.auto=100", "gc.autoDetach=false", "maintenance.autoDetach=false", "maintenance.strategy=gc"):
            self.git("config", *setting.split("="))
        repo.take(bundle, "refs/project-factory/x", base, "x", IDENTITY)
        self.assertGreater(int(self.git("count-objects").split()[0]), 2000)
        self.git("maintenance", "run", "--auto")
        self.assertLess(int(self.git("count-objects").split()[0]), 100, "the trap does not work: there was nothing to order")

    def test_a_small_bundle_does_not_take_all_the_memory(self) -> None:
        repo, bundle = Repo(self.project), self.home / "bundle"
        base = repo.main("main")
        bundle.write_bytes(bomb(base, 400 * 1024**2))
        self.assertLess(bundle.stat().st_size, 50_000)
        with mock.patch.object(git, "MAX_MEMORY", 300_000_000), self.assertRaisesRegex(Spoiled, "Git does not accept"):
            repo.take(bundle, "refs/project-factory/x", base, "feat: x", IDENTITY)
        taken = repo.take(bundle, "refs/project-factory/x", base, "feat: x", IDENTITY)
        self.assertTrue(taken, "with room for it, it is a commit like any other")

    def test_nothing_hides_in_the_commit(self) -> None:
        """A signature is part of the commit and nobody sees it: neither gitleaks nor the person."""
        signs = "cat > /dev/null; echo '[GNUPG:] SIG_CREATED ' >&2; "
        signs += "echo -----BEGIN PGP SIGNATURE-----; echo hidden; echo -----END PGP SIGNATURE-----"
        script = f"echo \"{signs}\" > .git/sign; sed -i '1i #!/bin/sh' .git/sign; chmod +x .git/sign"
        self.agent(script, "git config commit.gpgsign true; git config gpg.program /work/.git/sign", *GOOD)
        self.assertIn("no se puede recoger su trabajo", self.factory("start", "greet"))
        commit = self.git("cat-file", "commit", "refs/project-factory/greet-1")
        self.assertIn("hidden", commit, "the trap does not work: seeing it refused proves nothing")

    def test_no_copy_can_be_read_by_others(self) -> None:
        self.addCleanup(os.umask, os.umask(0o022))
        self.write({"verify.sh": "sleep 1\n"})
        self.save("a slow check")
        self.agent("sleep 1", *GOOD, review=("sleep 1", says(REVIEW)))
        seen: dict[str, set[int]] = {}
        with self.in_background("start", "greet") as process:
            while process.poll() is None:
                for copy in self.home.glob(".local/state/project-factory/workspaces/greeter/*/copy"):
                    with contextlib.suppress(OSError):  # it may have just gone
                        seen.setdefault(copy.parent.name, set()).add(copy.parent.stat().st_mode & 0o777)
                time.sleep(0.02)
        self.assertEqual(seen, {"greet-1": {0o700}, "greet-1.check": {0o700}, "greet-1.review": {0o700}})

    def test_orders_for_the_terminal_do_not_reach_it(self) -> None:
        self.write({"openspec/changes/greet/plan.md": PLAN.replace("It says hello", "It says hello\x1b[2J")})
        self.save("a plan with orders")
        error = {"type": "result", "subtype": "error_during_execution", "is_error": True}
        self.agent(events=({**error, "result": "\x1b]0;title\x07 Connection error"},))
        said = self.factory("start", "greet", fails=True) + self.factory("status") + self.desktop()
        self.assertIn("It says hello[2J", said)
        self.assertEqual(said.count("]0;title Connection error"), 3, "in the answer, in the status and in the notice")
        self.assertNotRegex(said, "[\x1b\x07]")

    def test_a_cut_while_the_state_is_written_leaves_the_one_before(self) -> None:
        plan = State("greeter", "greet", "f", "b", ["One"], 1)
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.home / "data")}):
            store.save(plan)
            plan.step = "check"
            with mock.patch.object(Path, "replace", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                store.save(plan)
            found = store.load("greeter", "greet")
        assert found
        self.assertEqual(found.step, "build")

    def test_it_stops_before_paying_apart(self) -> None:
        self.agent("sleep 60", events=({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "isUsingOverage": True}},))
        self.assertRegex(self.factory("start", "greet"), "espera (al .+ )?a las")

    def test_what_comes_after_the_end_changes_nothing(self) -> None:
        back = time.time() + 7200
        rejected = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": back}}
        self.agent(events=(rejected, {"type": "result", "subtype": "success", "is_error": True, "result": "You have hit your limit"}))
        self.assertRegex(self.factory("start", "greet"), "espera (al .+ )?a las")
        self.setUp()
        self.agent(*GOOD)
        self.write({"bin/claude": (self.home / "bin/claude").read_text() + "print('Warning: something at exit')\n"}, self.home)
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_a_plan_that_is_only_here_says_so(self) -> None:
        self.write({"openspec/changes/later/plan.md": PLAN})
        self.save("another plan", push=False)
        self.assertIn("súbelo antes", self.factory("start", "later", fails=True))

    def test_the_time_of_an_agent_ends_and_counts(self) -> None:
        self.agent(f"(setsid sleep 472.{os.getpid()} &); sleep 472.{os.getpid()}")
        limits = "from project_factory import cli; from project_factory.sandbox import run\n"
        short = f"{limits}import sys; sys.argv = ['factory', 'start', 'greet']; run.AGENT = run.Limits(seconds=4); sys.exit(cli.main())"
        said = subprocess.run([sys.executable, "-c", short], cwd=self.project, env=self.env, capture_output=True, text=True).stdout
        self.assertIn("ha fallado 2 veces: se ha acabado el tiempo", said)
        time.sleep(0.5)
        self.assertEqual(left(f"sleep 472.{os.getpid()}"), "")

    def test_an_order_that_takes_too_much_memory_does_not_close_its_hands(self) -> None:
        self.agent("python3 -c 'x = bytearray(6 * 1024 ** 3)'", *GOOD)
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_with_tools_of_its_own_it_does_not_start(self) -> None:
        self.agent(*GOOD, tools=["Bash"])
        self.assertIn("sus herramientas no son las del encierro", self.factory("start", "greet", fails=True))
        self.assertEqual(self.state()["attempts"], 0)

    def test_a_cut_loses_nothing(self) -> None:
        self.agent("echo hello > hello.txt", "sleep 60")
        order = [sys.executable, "-m", "project_factory.cli", "start", "greet"]
        copy = self.home / ".local/state/project-factory/workspaces/greeter/greet-1/copy/hello.txt"
        for n, how in enumerate((signal.SIGINT, signal.SIGKILL), 1):
            with self.subTest(how=how), subprocess.Popen(order, cwd=self.project, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
                for _ in range(300):
                    if copy.exists() and "construyendo" in self.factory("status"):
                        break
                    time.sleep(0.1)
                self.assertIn("Ya hay un agente trabajando", self.factory("start", "greet", fails=True))
                process.send_signal(how)
                process.wait()
                self.assertEqual(sum(self.state()["starts"].values()), n, "it counts before it starts")
                self.assertIn("parado: sigue solo en unos minutos", self.factory("status"))
        self.agent(TICK, leaves())  # without `hello.txt`: only the first one has written it
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertIn("hello.txt", self.git("ls-tree", "--name-only", "factory/greet-1"))
        self.assertIn("Its work is still in the folder", self.asked()[-2][2])


if __name__ == "__main__":
    unittest.main()
