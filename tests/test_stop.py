"""`factory stop`, and going on where it was."""

import os
import signal
import subprocess
import unittest

from tests.example import GOOD, NO_SANDBOX, PLAN, SANDBOX, SPEC, TICK, Example, leaves, left


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestStop(Example):
    def setUp(self) -> None:
        super().setUp()
        self.prepare()

    def test_it_stops_the_agent_and_keeps_its_work(self) -> None:
        self.agent(f"echo hello > hello.txt; sleep 473.{os.getpid()}")
        with self.in_background("start", "greet") as process:
            self.until("construyendo")
            self.until_file(".local/state/project-factory/workspaces/greeter/greet-1/copy/hello.txt")
            self.assertIn("parado por ti", self.factory("stop"))
            process.wait(timeout=10)
        self.assertEqual(left(f"sleep 473.{os.getpid()}"), "")
        self.assertIn("disable --now project-factory.timer", self.desktop())
        self.agent(TICK, leaves())  # without `hello.txt`: only the first one has written it
        self.factory("run")
        self.assertEqual(self.hub()["prs"], [], "a stopped plan does not go on by itself")
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertIn("hello.txt", self.git("ls-tree", "--name-only", "factory/greet-1"))

    def test_a_check_that_is_stopped_does_not_count_as_passed(self) -> None:
        """If it did, what fails would go to its pull request."""
        self.write({"verify.sh": "[ ! -e hello.txt ] || sleep 60\n"})
        self.save("a slow check")
        self.agent(*GOOD)
        with self.in_background("start", "greet") as process:
            self.until("comprobando")
            self.until_file(".local/state/project-factory/workspaces/greeter/greet-1.check/copy/hello.txt")
            self.factory("stop")
            process.wait(timeout=10)
        self.assertEqual(self.state()["step"], "check")

    def test_with_the_pull_request_open(self) -> None:
        self.agent(*GOOD)
        self.factory("start", "greet")
        self.factory("stop")
        self.agent("exit 1")
        self.assertIn("PR abierta", self.factory("start", "greet"))
        self.assertEqual(len(self.hub()["prs"]), 1)

    def test_closing_the_terminal_ends_well_and_it_goes_on_alone(self) -> None:
        self.agent(f"echo hello > hello.txt; sleep 474.{os.getpid()}")
        with self.in_background("start", "greet") as process:
            self.until_file(".local/state/project-factory/workspaces/greeter/greet-1/copy/hello.txt")
            process.send_signal(signal.SIGHUP)
            self.assertEqual(process.wait(timeout=10), 1)
        self.assertEqual(left(f"sleep 474.{os.getpid()}"), "")
        self.agent(TICK, leaves())  # without `hello.txt`: only the first one has written it
        self.factory("run")
        self.assertIn("PR abierta", self.factory("status"))
        self.assertIn("hello.txt", self.git("ls-tree", "--name-only", "factory/greet-1"))

    def test_it_also_stops_before_anything_is_saved(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN.replace('"greet"', '"other"'), "verify.sh": "sleep 8\n"})
        self.save("a slow check")
        self.agent(*GOOD)
        for change in ("other", "greet"):
            with self.subTest(change):
                with self.in_background("start", change) as process:
                    self.until(f"greeter/{change}: compruebo el proyecto")
                    self.assertIn(f"{change}: parado antes de empezar", self.factory("stop"))
                    self.assertEqual(process.wait(timeout=10), 1)
                self.assertEqual(self.asked(), [])

    def test_it_stops_with_wrong_settings(self) -> None:
        self.agent("sleep 60")
        with self.in_background("start", "greet") as process:
            self.until("construyendo")
            file = self.home / ".config/project-factory/projects/greeter.toml"
            file.write_text(file.read_text(encoding="utf-8") + 'see = ["/gone:/opt/x"]\n', encoding="utf-8")
            self.assertIn("parado por ti", self.factory("stop"))
            process.wait(timeout=10)

    def test_asking_for_a_change_starts_it_again(self) -> None:
        self.agent(*GOOD)
        self.factory("start", "greet")
        self.factory("stop")
        self.assertFalse((self.home / ".config/systemd/user/project-factory.timer").exists())
        self.agent("echo more > more.txt", leaves())
        self.assertIn("PR abierta", self.factory("fix", "one more file"))
        self.assertTrue((self.home / ".config/systemd/user/project-factory.timer").exists())

    def test_a_stopped_plan_lets_another_one_start(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN.replace('"greet"', '"other"'), "openspec/changes/other/specs/greet/spec.md": SPEC})
        self.save("two plans")
        self.agent(*GOOD)
        self.factory("start", "greet")
        self.factory("stop")
        self.agent("echo more > more.txt", TICK.replace("greet", "other"), leaves())
        self.assertIn("other (greeter): fase 1 de 2, PR abierta", self.factory("start", "other"))
        self.assertIn("ya tiene un plan en marcha: other", self.factory("start", "greet", fails=True))
        self.assertIn("other (greeter)", self.factory("stop"))

    def test_with_two_stopped_plans_the_person_chooses(self) -> None:
        self.write({"openspec/changes/other/plan.md": PLAN, "openspec/changes/other/specs/greet/spec.md": SPEC})
        self.save("two plans")
        for change in ("greet", "other"):
            self.agent("echo more > more.txt", TICK.replace("greet", change), leaves())
            self.factory("start", change)
            self.factory("stop")
        before = len(self.asked())
        said = self.factory("fix", "blue", fails=True)
        self.assertIn("Hay varios planes, y todos están parados: greet, other. Para seguir con uno, «factory start <cambio>»", said)
        self.assertEqual(len(self.asked()), before)
        self.factory("start", "other")
        self.agent("echo blue > more.txt", leaves())
        self.assertIn("other (greeter): fase 1 de 2, PR abierta", self.factory("fix", "blue"))

    def test_from_another_folder_it_says_where_its_orders_are_given(self) -> None:
        self.agent(*GOOD)
        self.factory("start", "greet")
        self.assertIn("sigue con «factory start greet»", said := self.factory("stop") + self.factory("status"))
        self.assertNotIn("carpeta", said, "they work here")
        there, self.project = self.project, self.home / "other"
        subprocess.run(["git", "init", "--quiet", str(self.project)], check=True)
        self.assertIn(f"\n  Sus órdenes se dan en su carpeta: {there}\n", self.factory("status"))
        for folder, why in ((self.project, "other no está preparado: pasa antes «factory project»"), (self.home, f"{self.home} no es un proyecto con Git")):
            self.project = folder
            for order in (("start", "greet"), ("fix", "x"), ("answer", "1"), ("stop",)):
                with self.subTest(order=order, folder=folder.name):
                    said = self.factory(*order, fails=True)
                    self.assertTrue(said.endswith(f". Si es para un plan ya empezado, en su carpeta: {there}\n"), said)
                    self.assertIn("Este proyecto no tiene ningún plan en marcha" if order == ("stop",) and folder != self.home else why, said)

    def test_without_a_plan(self) -> None:
        self.assertIn("no tiene ningún plan en marcha", self.factory("stop", fails=True))


if __name__ == "__main__":
    unittest.main()
