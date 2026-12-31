"""`factory run`, what the timer starts: after a merge, after a cut, and when it has to stop."""

import contextlib
import fcntl
import itertools
import json
import os
import threading
import time
import unittest
from collections.abc import Iterator
from typing import Any
from unittest import mock

from project_factory.core.errors import Refused
from project_factory.core.state import BUILD, CHECK, OPEN, State
from project_factory.flow import plans, rounds
from project_factory.store import files as store
from tests.example import GOOD, NO_SANDBOX, PLAN, REVIEW, SANDBOX, SPEC, TICK, VERIFY, Example, leaves, says

SECOND = (
    "echo bye > bye.txt; sed -i 's/\\[ \\]/[x]/' openspec/changes/greet/plan.md",
    "mkdir -p openspec/changes/archive; mv openspec/changes/greet openspec/changes/archive/2030-01-02-greet",
    leaves(commit_message="feat: say goodbye"),
)


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestGoOn(Example):
    def setUp(self) -> None:
        super().setUp()
        self.prepare()
        self.agent(*GOOD)

    def copies(self) -> list[str]:
        return sorted(folder.name for folder in (self.home / ".local/state/project-factory/workspaces/greeter").iterdir())

    def test_a_merge_starts_the_next_phase_and_the_last_one_ends(self) -> None:
        self.factory("start", "greet")
        self.assertIn("enable --now project-factory.timer", self.desktop())
        self.factory("run")
        self.assertEqual(len(self.hub()["prs"]), 1, "nothing is merged yet")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta: https://github.com/example/greeter/pull/2", self.factory("status"))
        self.assertEqual(self.git("log", "--format=%s", "origin/main..factory/greet-2"), "feat: say goodbye")
        merged = self.git("ls-remote", "origin", "main").split()[0]
        self.assertEqual(self.git("rev-parse", "factory/greet-2~1"), merged, "it starts from what was merged")
        self.assertEqual(self.copies(), ["greet-2"], "the one of a merged phase is not kept")
        self.merge()
        self.factory("run")
        self.assertIn("terminado", self.factory("status"))
        self.assertIn("disable --now project-factory.timer", self.desktop())
        self.assertFalse((self.home / ".config/systemd/user/project-factory.timer").exists())
        self.assertIn("openspec/changes/archive/2030-01-02-greet/plan.md", self.git("ls-tree", "-r", "--name-only", "origin/main"))
        self.assertIn("archive the change, as", self.asked()[-2][2])
        self.assertIn("Do not archive the change", self.asked()[0][2])
        self.assertEqual(sum(self.state()["starts"].values()), 4, "the ones of both phases")
        self.assertIn("ya está terminado. Si este es otro, ponle otro nombre a su carpeta", self.factory("start", "greet", fails=True))

    def test_the_last_phase_has_to_archive_the_change(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.agent(SECOND[0], SECOND[2])
        self.factory("run")
        self.assertIn("falta archivar el cambio", self.factory("status"))

    def test_the_last_phase_with_something_to_do_archives_the_change(self) -> None:
        self.write({"openspec/changes/greet/plan.md": PLAN.replace("[ ] Write `bye.txt`\n- [ ]", "[x] Write `bye.txt`\n- [x]")})
        self.save("the second one is done by hand")
        self.assertIn("falta archivar el cambio", self.factory("start", "greet"))
        self.assertIn("archive the change, as", self.asked()[0][2])
        self.agent(SECOND[1], leaves())
        self.assertIn("PR abierta", self.factory("answer", "1"))
        self.merge()
        self.factory("run")
        self.assertIn("terminado", self.factory("status"))
        self.assertNotIn("changes/greet/", self.git("ls-tree", "-r", "--name-only", "origin/main"))

    def test_it_does_not_say_to_merge_what_github_has_in_red(self) -> None:
        self.assertIn("mírala y, si GitHub no está en rojo, fusiónala", self.factory("start", "greet"), "nobody knows yet")
        for bucket, text in (("pending", "GitHub todavía la está comprobando"), ("fail", "GitHub está en rojo"), ("cancel", "GitHub está en rojo")):
            with self.subTest(bucket):
                self.hub(checks=[{"bucket": "pass"}, {"bucket": bucket}, {"bucket": "skipping"}])
                self.factory("run")
                self.assertIn(text, said := self.factory("status"))
                self.assertNotIn("fusiónala", said)
        self.assertEqual(self.desktop().count("GitHub está en rojo"), 1, "it is told, and only once")
        self.assertNotIn("todavía la está comprobando", self.desktop(), "for that there is nothing to do")
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        self.assertNotIn("GitHub está en rojo", self.factory("fix", "más corto"), "that was of the commit before")
        for change in ({"checks": [{"bucket": "pass"}]}, {"odd": {"pr checks": "<html>502</html>"}}):
            self.hub(**change)
            self.factory("run")
            self.assertIn("fusiónala", self.factory("status"))
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta", self.factory("status"))

    def test_what_was_in_red_and_is_not_any_more_is_told(self) -> None:
        """Somebody starts the check again on GitHub: while it runs there is nothing to say, and then there is."""
        self.factory("start", "greet")
        told = [self.notices()]
        for bucket in ("pending", "fail", "pending", "pending", "fail", "fail", "pending", "pass", "pass"):
            self.hub(checks=[{"bucket": bucket}])
            self.factory("run")
            told.append(self.notices())
        self.assertEqual([after - before for before, after in itertools.pairwise(told)], [0, 1, 0, 0, 1, 0, 0, 1, 0], "also if it is in red again")
        self.assertIn("fusiónala", self.desktop().rpartition("notify-send")[2])

    def test_a_plan_that_is_stopped_does_not_say_how_github_was(self) -> None:
        """Nobody looks at it any more: what was seen last may not be true."""
        self.factory("start", "greet")
        for bucket in ("pending", "fail"):
            with self.subTest(bucket):
                self.hub(checks=[{"bucket": bucket}])
                self.factory("run")
                self.factory("stop")
                said = self.factory("status")
                self.assertIn("mírala y, si GitHub no está en rojo, fusiónala", said)
                self.assertNotIn("todavía la está comprobando", said)
                self.factory("start", "greet")

    def test_closed_without_merging_is_a_question(self) -> None:
        self.factory("start", "greet")
        self.merge("CLOSED")
        for _ in range(2):  # the timer goes on while nobody answers
            self.factory("run")
            self.assertIn("se ha cerrado sin fusionar", self.factory("status"))
        self.assertEqual(len(self.hub()["prs"]), 1)
        self.assertIn("PR abierta: https://github.com/example/greeter/pull/2", self.factory("answer", "1"))
        self.assertEqual([p["head"] for p in self.hub()["prs"]], ["greet-1", "greet-1-again-2"])
        self.assertEqual(self.copies(), ["greet-1-again-2"])

    def test_what_is_fixed_in_the_main_branch_reaches_a_phase_that_starts_again(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.somebody("main", {"verify.sh": "echo main is broken; exit 1\n"})
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("3. Empezar la fase de nuevo, desde la rama principal de ahora", self.factory("status"))
        self.assertIn("    3. Empezar la fase de nuevo, desde la rama principal de ahora", self.state()["says"], "for a program too")
        fixed = self.somebody("main", {"verify.sh": VERIFY})
        self.assertIn("fase 2 de 2, PR abierta", self.factory("answer", "3"))
        self.assertEqual((self.state()["base"], self.hub()["prs"][-1]["head"]), (fixed, "greet-2-again-2"))

    def test_a_plan_that_is_corrected_reaches_a_phase_that_starts_again(self) -> None:
        self.agent(leaves(outcome="plan-gap", notes="El plan nombra otra librería"))
        self.factory("start", "greet")
        better = PLAN.replace("The program greets.", "The program greets with the right library.")
        self.somebody("main", {"openspec/changes/greet/plan.md": better})
        again = "Empezar la fase de nuevo, desde la rama principal de ahora"
        self.assertIn(f"\n    o escribe: {again}\n  Contesta con tus palabras, como «factory answer \"…\"»\n", self.factory("status"))
        self.assertIn("El plan ha cambiado en la rama main", self.factory("answer", again))
        self.agent("grep 'the right library' openspec/changes/greet/plan.md && echo hello > hello.txt", *GOOD[1:])
        self.assertIn("PR abierta", self.factory("answer", "sí"))
        self.assertEqual(self.git("show", "factory/greet-1-again-2:hello.txt"), "hello")

    def test_it_does_not_go_on_without_a_phase_that_was_undone(self) -> None:
        self.factory("start", "greet")
        self.merge()
        ticked = self.git("show", "factory/greet-1:openspec/changes/greet/plan.md")
        self.somebody("main", {"openspec/changes/greet/plan.md": PLAN})
        before = len(self.asked())
        self.factory("run")
        self.assertIn("La fase 1 se fusionó, pero en la rama main de ahora tiene casillas sin marcar", self.factory("status"))
        self.assertEqual(len(self.asked()), before)
        self.somebody("main", {"openspec/changes/greet/plan.md": f"{ticked}\n"})
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta", self.factory("status"))

    def test_merged_into_another_branch_is_not_the_end(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.merge(to="develop")
        self.factory("run")
        said = self.factory("status")
        self.assertIn("fase 2 de 2, espera tu respuesta", said)
        self.assertIn("La fase 2 se fusionó, pero en la rama main", said)
        self.somebody("develop", {}, "main")
        self.factory("run")
        self.assertIn("fase 2 de 2, terminado", self.factory("status"))

    def test_a_plan_changed_in_the_main_branch_is_a_question(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.git("pull", "--quiet", "origin", "main")
        plan = self.project / "openspec/changes/greet/plan.md"
        plan.write_text(plan.read_text(encoding="utf-8").replace("`bye.txt`", "`goodbye.txt`"), encoding="utf-8")
        self.save("another plan")
        self.factory("run")
        self.assertIn("El plan ha cambiado en la rama main", self.factory("status"))
        self.agent(*SECOND)
        self.assertIn("fase 2 de 2, PR abierta", self.factory("answer", "sí"))

    def another_plan(self, old: str, new: str) -> None:
        """A person changes the plan in the main branch, where it is after the merge."""
        self.git("pull", "--quiet", "origin", "main")
        plan = self.project / "openspec/changes/greet/plan.md"
        plan.write_text(plan.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        self.save("another plan")

    def test_the_approved_plan_is_back_in_the_main_branch(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.another_plan("It says goodbye", "It shouts")
        self.factory("run")
        self.factory("answer", "no")
        self.assertIn("El plan ha cambiado", self.factory("status"))
        self.another_plan("It shouts", "It says goodbye")
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta", self.factory("status"))

    def test_a_yes_is_only_for_the_plan_that_was_there(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.another_plan("It says goodbye", "It shouts")
        self.factory("run")
        self.another_plan("It shouts", "It deletes everything")
        before = len(self.asked())
        self.assertIn("El plan ha cambiado", self.factory("answer", "sí"))
        self.assertEqual(len(self.asked()), before)

    def test_a_plan_that_is_not_there_any_more(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.git("pull", "--quiet", "origin", "main")
        self.git("rm", "-r", "--quiet", "openspec/changes/greet")
        self.save("no plan")
        self.factory("run")
        before = len(self.asked())
        self.assertIn("No puedo seguir con el plan", self.factory("answer", "sí"))
        self.assertEqual(len(self.asked()), before)

    def test_a_plan_that_now_has_fewer_phases_ends(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.git("pull", "--quiet", "origin", "main")
        plan = self.project / "openspec/changes/greet/plan.md"
        text = plan.read_text(encoding="utf-8")
        plan.write_text(text[: text.index("## Phase 2")] + text[text.index("## Next step") :], encoding="utf-8")
        self.save("only one phase")
        self.factory("run")
        self.assertIn("terminado", self.factory("answer", "sí"))

    def test_closed_and_then_opened_again_or_merged(self) -> None:
        self.factory("start", "greet")
        self.merge("CLOSED")
        self.factory("run")
        self.merge("OPEN")
        self.factory("run")
        self.assertIn("PR abierta", self.factory("status"))
        self.merge("CLOSED")
        self.factory("run")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta", self.factory("status"))

    def test_no_and_leave_it_start_nothing_and_stop_it(self) -> None:
        self.factory("start", "greet")
        self.merge("CLOSED")
        self.factory("run")
        before = len(self.asked())
        for words in ("no", "dejarlo parado.", "2"):
            with self.subTest(words):
                self.assertIn("parado por ti", self.factory("answer", words))
                self.assertEqual(len(self.asked()), before)
        self.assertFalse((self.home / ".config/systemd/user/project-factory.timer").exists())
        self.assertIn("PR abierta", self.factory("answer", "1"))

    def test_a_cut_after_creating_the_pull_request_does_not_open_another(self) -> None:
        for how in ("OPEN", "CLOSED", "MERGED"):
            with self.subTest(how):
                self.setUp()
                self.hub(slow=20)
                with self.in_background("start", "greet") as process:
                    for _ in range(600):
                        if self.hub_now()["prs"]:
                            break
                        time.sleep(0.1)
                    process.kill()
                self.hub(slow=0)
                self.merge(how)
                self.agent(*SECOND)
                self.factory("run")
                self.factory("run")
                self.assertEqual([p["head"] for p in self.hub()["prs"]], ["greet-1", "greet-2"] if how == "MERGED" else ["greet-1"])

    def test_a_state_that_cannot_be_read_does_not_stop_the_others(self) -> None:
        self.factory("start", "greet")
        self.write({"another/x.json": "{}"}, self.home / ".local/share/project-factory")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.factory("run")
        said = self.factory("status")
        self.assertIn("fase 2 de 2, PR abierta", said)
        self.assertIn("another/x.json", said)
        self.assertEqual(self.desktop().count("Un plan no se puede leer"), 1)

    def test_the_end_is_told_also_after_a_round_without_network(self) -> None:
        self.factory("start", "greet")
        self.change_state(phase=2)
        for n in (21, 134, 87):
            self.hub(broken=f"no network after {n} ms")
            self.factory("run")
        self.assertEqual(self.desktop().count("no network"), 1, "the same trouble, with other words")
        self.hub(broken="")
        self.merge()
        self.somebody("main", {"openspec/changes/greet/plan.md": PLAN.replace("[ ]", "[x]")})
        self.factory("run")
        self.assertIn("greet: terminado", self.desktop())
        self.assertNotIn("no network", self.factory("status"))

    def test_closed_twice_is_told_twice(self) -> None:
        self.factory("start", "greet")
        for how in ("CLOSED", "OPEN", "CLOSED"):
            self.merge(how)
            self.factory("run")
        self.assertEqual(self.desktop().count("se ha cerrado sin fusionar"), 2)

    def test_the_same_question_after_an_answer_is_told_again(self) -> None:
        self.agent("true")
        self.factory("start", "greet")
        before = self.notices()
        self.factory("answer", "1")
        self.assertEqual(self.notices(), before + 1, "the agents have worked in between, and nobody was looking")

    def test_a_phase_that_a_person_did_by_hand_is_not_done_again(self) -> None:
        self.factory("start", "greet")
        self.merge()
        self.another_plan("[ ]", "[x]")
        before = len(self.asked())
        self.factory("run")
        self.assertIn("terminado", self.factory("status"))
        self.assertEqual(len(self.asked()), before)

    def test_a_notice_is_only_text(self) -> None:
        self.agent(leaves(outcome="needs-human", questions=[{"text": "<b>Which</b>?", "options": ["a", "b"], "recommended": "a"}]))
        self.factory("start", "greet")
        self.assertIn("&lt;b&gt;Which", self.desktop())

    def test_merged_with_a_change_half_done(self) -> None:
        self.factory("start", "greet")
        self.change_state(step="build")
        self.merge()
        before = len(self.asked())
        self.factory("run")
        self.assertIn("con tu último cambio a medias", self.factory("status"))
        self.assertEqual(len(self.asked()), before)
        self.agent(*SECOND)
        self.assertIn("fase 2 de 2, PR abierta", self.factory("answer", "1"))

    def test_two_plans_one_after_the_other(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN.replace('"greet"', '"other"'), "openspec/changes/other/specs/greet/spec.md": SPEC})
        self.save("two plans")
        self.factory("start", "greet")
        self.assertIn("ya tiene un plan en marcha: greet", self.factory("start", "other", fails=True))
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.merge()
        self.factory("run")
        self.agent("echo more > more.txt", TICK.replace("greet", "other"), leaves())
        self.assertIn("other (greeter): fase 1 de 2, PR abierta", self.factory("start", "other"))
        self.assertIn("enable --now", self.desktop().rpartition("disable --now")[2])

    def test_what_is_wrong_in_one_project_does_not_stop_the_others(self) -> None:
        self.factory("start", "greet")
        data = self.home / ".local/share/project-factory"
        state = json.loads((data / "greeter/greet.json").read_text(encoding="utf-8"))
        self.write({"a-broken-one/greet.json": json.dumps(state | {"project": "a-broken-one"})}, data)
        self.write({"a-broken-one.toml": "path = 3"}, self.home / ".config/project-factory/projects")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        said = self.factory("status")
        self.assertIn("No ha podido seguir: No entiendo los ajustes", said)
        self.assertIn("greet (greeter): fase 2 de 2, PR abierta", said)

    def test_the_timer_finds_the_same_things_and_no_keys(self) -> None:
        self.env |= {"CLAUDE_CONFIG_DIR": f"{self.home}/.claude", "GH_TOKEN": "a-key", "ANTHROPIC_API_KEY": "a-key"}
        self.factory("start", "greet")
        service = (self.home / ".config/systemd/user/project-factory.service").read_text(encoding="utf-8")
        self.assertIn(f'Environment="PATH={self.home}/bin:/usr/bin"', service)
        self.assertIn("CLAUDE_CONFIG_DIR=", service)
        self.assertRegex(service, r"(?m)^ExecStart=.* -P -m project_factory.cli run$")
        timer = (self.home / ".config/systemd/user/project-factory.timer").read_text(encoding="utf-8")
        for line in ("OnActiveSec=1min", "OnUnitInactiveSec=3min", "WantedBy=timers.target"):
            self.assertIn(f"\n{line}\n", timer)
        self.assertNotIn("a-key", service)

    def test_it_waits_for_the_quota_and_goes_on(self) -> None:
        back = time.time() + 7200
        self.agent(events=({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": back}},))
        self.factory("start", "greet")
        self.agent(*GOOD)
        self.factory("run")
        self.assertEqual(self.hub()["prs"], [])
        self.change_state(resume_after=time.time() - 1)
        self.factory("run")
        self.assertEqual(len(self.hub()["prs"]), 1)

    def test_the_person_can_say_that_the_quota_is_back(self) -> None:
        self.agent(events=({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": time.time() + 500_000}},))
        self.assertIn("espera al", self.factory("start", "greet"))
        self.agent(*GOOD)
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_two_rounds_at_once_do_not_clash(self) -> None:
        self.agent("sleep 10", *GOOD)
        with self.in_background("start", "greet") as first:
            self.until("construyendo")
            self.factory("run")
            said = self.factory("start", "greet", fails=True)
            self.assertIn("Ya hay un agente trabajando, en greeter/greet", said)
            self.assertIn("Repite la orden cuando acabe", said)
            first.wait()
        self.assertEqual(len(self.hub()["prs"]), 1)
        self.assertEqual(len(self.asked()), 2, "one that builds and one that reviews")

    def test_what_a_person_asks_for_waits_for_the_look_of_the_timer(self) -> None:
        self.factory("start", "greet")
        self.agent("echo short > short.txt", leaves(commit_message="fix: shorter"))
        with (self.home / ".local/share/project-factory/lock").open("a+", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            threading.Timer(2, lock.close).start()
            self.assertIn("PR abierta", self.factory("fix", "más corto"))

    def test_too_many_agents_in_a_day(self) -> None:
        self.factory("start", "greet")
        self.change_state(step="build", starts={time.strftime("%Y-%m-%d"): 12})
        before = len(self.asked())
        said = self.factory("start", "greet")
        self.assertRegex(said, r"espera al \d\d/\d\d a las 00:00")
        self.assertIn("ya han trabajado 12 agentes", said)
        self.assertIn("ya han trabajado 12 agentes", self.desktop())
        self.factory("run")
        self.assertEqual(len(self.asked()), before)

    def test_without_network_it_says_so_once_and_goes_on_later(self) -> None:
        self.factory("start", "greet")
        before = self.notices()
        self.hub(broken="no network")
        self.factory("run")
        self.assertIn("no network", self.factory("status"))
        self.factory("run")
        self.assertEqual(self.notices(), before + 1)
        self.hub(broken="")
        self.merge()
        self.agent(*SECOND)
        self.factory("run")
        self.assertIn("fase 2 de 2, PR abierta", self.factory("status"))
        self.assertNotIn("no network", self.factory("status"))

    def test_each_failure_outside_waits_a_little_longer_and_the_person_can_go_first(self) -> None:
        self.factory("start", "greet")
        self.change_state(step="publish", address="")
        self.hub(broken="no network")
        waits = []
        for _ in range(3):
            self.change_state(resume_after=0)
            self.factory("run")
            waits.append(round((self.state()["resume_after"] - time.time()) / 60))
        self.assertEqual(waits, [15, 30, 60])
        self.change_state(address="https://github.com/example/greeter/pull/1")
        self.factory("run")
        self.assertEqual(self.state()["slips"], 3, "looking while it waits is not another failure")
        self.change_state(address="")
        self.hub(broken="")
        self.factory("run")
        self.assertIn("no network", self.factory("status"), "it is still waiting, and it says why")
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_the_person_is_told_when_it_is_their_turn(self) -> None:
        self.factory("start", "greet")
        self.assertIn("notify-send --app-name=project-factory -- greet: PR abierta: https://github.com/example/greeter/pull/1", self.desktop())
        before = self.desktop().count("notify-send")
        self.factory("run")
        self.assertEqual(self.desktop().count("notify-send"), before, "only when something changes")

    def test_a_cut_in_each_step_neither_repeats_nor_loses(self) -> None:
        """Killed while it does each step. The next round goes on from there, and there is one pull request."""
        for step, slow in (("construyendo", "agent"), ("comprobando", "verify"), ("revisando", "review"), ("subiendo la PR", "gh")):
            with self.subTest(step):
                self.setUp()
                gh = (self.home / "bin/gh").read_text(encoding="utf-8")
                if slow == "verify":
                    self.write({"verify.sh": "[ ! -e hello.txt ] || [ -e /work/.git/refs/heads/x ] || sleep 6\n"})
                    self.save("a slow check")
                if slow == "gh":
                    self.write({"bin/gh": gh.replace("import json", "import time; time.sleep(4)\nimport json", 1)}, self.home)
                first = ("echo hello > hello.txt; sleep 20",) if slow == "agent" else ()
                self.agent(*first, *GOOD, review=("sleep 20",) if slow == "review" else (says(REVIEW),))
                with self.in_background("start", "greet") as process:
                    self.until(step)
                    self.assertIn("enable --now", self.desktop(), "the timer is there before anything can be cut")
                    process.kill()
                self.write({"bin/gh": gh}, self.home)
                self.agent(*(GOOD if slow == "agent" else ("exit 1",)))
                self.factory("run")
                self.assertIn("PR abierta", self.factory("status"))
                self.assertEqual(len(self.hub()["prs"]), 1)


class TestOneRound(Example):
    """Without agents: what is around the steps."""

    def setUp(self) -> None:
        super().setUp()
        self.prepare()
        patched = mock.patch.dict(os.environ, self.env, clear=True)
        patched.start()
        self.addCleanup(patched.stop)
        for change in ("greet", "other"):
            store.save(State("greeter", change, "f", "b", ["One"], 1))

    def go_on(self, build: Any, check: Any = None) -> State:
        """One round of the first plan with those steps."""
        state = store.load("greeter", "greet")
        assert state
        steps = mock.patch.dict(rounds.STEPS, {BUILD: build, CHECK: check})
        with mock.patch.object(rounds, "_since_last_time", lambda _, state: state), steps:
            try:
                rounds.go_on(state, lambda _: None)
            finally:
                state = store.load("greeter", "greet")
                assert state
        return state

    def test_what_nobody_expected_is_written_and_waits(self) -> None:
        with self.assertRaises(KeyError):
            self.go_on(mock.Mock(side_effect=KeyError("odd")))
        state = store.load("greeter", "greet")
        assert state
        self.assertIn("error inesperado (KeyError: 'odd')", state.trouble)
        self.assertGreater(state.resume_after, time.time() + 600)

    def test_a_stop_between_two_steps_is_seen(self) -> None:
        def stops(_: object, state: State, __: object) -> None:
            state.step = CHECK
            store.set_stopped(state, True)

        check = mock.Mock(side_effect=AssertionError("it did not stop"))
        self.assertEqual(self.go_on(stops, check).step, CHECK)

    def test_what_nobody_expected_in_one_plan_does_not_stop_the_others(self) -> None:
        said: list[str] = []
        with mock.patch.object(plans, "go_on", side_effect=[KeyError("odd"), Refused("no network")]) as go_on:
            plans.run(said.append)
        self.assertEqual([call.args[0].change for call in go_on.call_args_list], ["greet", "other"])
        self.assertRegex(said[0], r"(?s)^greet: Traceback .*plans\.py.*KeyError: 'odd'", "it stays in the journal of systemd")
        self.assertEqual(said[1], "other: no network")

    def test_an_order_reads_its_plan_when_its_turn_comes(self) -> None:
        """Another one may have changed it while this one waited: what the person said there would be lost."""
        plan, other = (State("greeter", change, "f", "b", ["One"], 1, step=OPEN) for change in ("greet", "other"))
        store.save(plan)
        store.set_stopped(other, True)

        @contextlib.contextmanager
        def alone(who: str) -> Iterator[None]:
            plan.rebuild("más corto")
            store.save(plan)
            yield

        hub = mock.Mock(**{"return_value.state.return_value": "OPEN"})
        with (
            mock.patch.object(plans, "GitHub", hub), mock.patch.object(plans, "go_on"), mock.patch.object(store, "alone", alone),
            self.assertRaisesRegex(Refused, "Ahora no hay una PR que cambiar"),
        ):  # fmt: skip
            plans.fix(self.project, "y en azul", lambda _: None)
        self.assertEqual([state.asked for state in store.every()], [["más corto"], []])

    def test_a_plan_that_is_stopped_just_before_its_turn_does_not_go_on(self) -> None:
        @contextlib.contextmanager
        def alone(who: str) -> Iterator[None]:
            for state in store.every():
                store.set_stopped(state, True)
            yield

        with mock.patch.object(plans, "go_on") as go_on, mock.patch.object(store, "alone", alone):
            plans.run(lambda _: None)
        go_on.assert_not_called()


if __name__ == "__main__":
    unittest.main()
