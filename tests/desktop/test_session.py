"""What is left in the desktop of the person: the timer, that has to be only ours, and the notices, that are only text."""

import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from project_factory.desktop import session
from tests.example import ROOT


class TestSession(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="factory-desktop-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()

    def service(self, **env: str) -> str:
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home), **env}), mock.patch.object(session, "_systemctl"):
            session.watch(True)
        return (self.home / "systemd/user/project-factory.service").read_text(encoding="utf-8")

    def test_what_is_strange_in_the_environment_gives_no_orders_to_systemd(self) -> None:
        said = self.service(PATH='/a%h:/b"c:/d\\e\nExecStartPre=/bin/evil')
        self.assertIn('\nEnvironment="PATH=/a%%h:/b\\"c:/d\\\\eExecStartPre=/bin/evil"\n', said)
        self.assertEqual(len([line for line in said.splitlines() if line.startswith("Exec")]), 1)

    def test_the_agent_of_keys_of_one_session_is_not_kept(self) -> None:
        self.assertNotIn("SSH_AUTH_SOCK", self.service(SSH_AUTH_SOCK="/tmp/ssh-x/agent.1"))  # noqa: S108 — only a name
        self.assertIn("SSH_AUTH_SOCK=/run/user/1000/agent", self.service(SSH_AUTH_SOCK="/run/user/1000/agent"))

    def test_a_file_in_the_home_folder_does_not_run(self) -> None:
        """systemd starts it there, and Python would take a `json.py` of that folder for its own."""
        (self.home / "json.py").write_text(f"open({str(self.home / 'escaped')!r}, 'w')\n", encoding="utf-8")
        order = shlex.split(next(line for line in self.service().splitlines() if line.startswith("ExecStart=")).removeprefix("ExecStart="))
        env = {"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(self.home), "PATH": "/usr/bin"}
        self.assertEqual((order[0], order[-1]), (sys.executable, "run"))
        subprocess.run([*order[:-1], "status"], cwd=self.home, env=env, capture_output=True, check=True)
        self.assertFalse((self.home / "escaped").exists())
        subprocess.run([*(x for x in order[:-1] if x != "-P"), "status"], cwd=self.home, env=env, capture_output=True)
        self.assertTrue((self.home / "escaped").exists(), "the trap does not work: seeing that it did not run proves nothing")

    def test_a_notice_is_only_text(self) -> None:
        with mock.patch.object(subprocess, "run") as run:
            session.notify("one\x1b[2J", "<b>x</b> \\074img src=x\\076 \x1b]0;title\x07")
        self.assertEqual(run.call_args.args[0][-2:], ["one[2J", "&lt;b&gt;x&lt;/b&gt; \\\\074img src=x\\\\076 ]0;title"])

    def test_a_desktop_that_does_not_answer_stops_nothing(self) -> None:
        """The plan is saved after the notice: an error here would lose why it waits."""
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("notify-send", 10)):
            with self.subTest(error), mock.patch.object(subprocess, "run", side_effect=error):
                session.notify("one", "two")


if __name__ == "__main__":
    unittest.main()
