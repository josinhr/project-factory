"""The traps: what an agent could try, in the real sandbox. Each one is also tried without the door that stops it, to see that it bites."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

from project_factory.core.errors import Refused
from project_factory.sandbox import enclosure, hands, run, workspace
from project_factory.sandbox.enclosure import Sight, Space
from tests.example import NO_SANDBOX, SANDBOX, left

# From Python, so that they do not depend on what is installed. keyctl 0 asks for the keyring of the session.
KEYRING = "python3 -c 'import ctypes; c = ctypes.CDLL(None, use_errno=True); exit(0 if c.syscall(250, 0, -3, 1) > 0 else 1)'"
CONNECT = "python3 -c 'import socket; socket.create_connection((\"{}\", {}), 3)'"
LIMITS = run.Limits(seconds=30, memory="300M", processes=40)
# What thinks, only to ask its hands for one order and say what they answer
CALL = """
import json, socket, sys, time
wire = socket.socket(socket.AF_UNIX)
for _ in range(100):
    try: wire.connect(sys.argv[1]); break
    except OSError: time.sleep(0.1)
asks = {"id": 1, "method": "tools/call", "params": {"name": "Bash", "arguments": {"command": sys.argv[2]}}}
file = wire.makefile("rwb"); file.write(json.dumps(asks).encode() + b"\\n"); file.flush(); print(file.readline())
"""


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestTraps(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="factory-traps-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.space = Space(self.home / "space")
        self.space.copy.mkdir(parents=True)
        self.space.out.mkdir()
        self.secret = self.home / "secret"
        self.secret.write_text("a key of the person")
        self.cache = self.home / "cache"
        self.cache.mkdir()
        (self.cache / "library").write_text("good")

    def inside(self, order: str, sight: Sight | None = None) -> tuple[int | None, str]:
        return run.run(enclosure.working(self.space, ("bash", "-c", order), sight or Sight()), LIMITS, self.space.root)

    def bites(self, order: str) -> None:
        """Outside the sandbox it works: if it did not, seeing it fail inside would prove nothing."""
        done = subprocess.run(["bash", "-c", order], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, f"the trap does not even work outside: {order}\n{done.stderr}")

    def fails_only_inside(self, order: str) -> None:
        self.bites(order)
        self.assertNotEqual(self.inside(order)[0], 0, order)

    def test_the_keys_and_the_rest_of_the_computer_do_not_exist(self) -> None:
        for order in (f"cat {self.secret}", f"ls {Path.home()}", "ls /run/user", "ls /etc/hostname", "ls /var/lib", "ls /sys/class", f"kill -0 {os.getpid()}"):
            with self.subTest(order):
                self.fails_only_inside(order)

    def test_a_link_to_a_key_leads_nowhere(self) -> None:
        self.assertNotEqual(self.inside(f"ln -s {self.secret} x && cat x")[0], 0)

    def test_there_is_no_network(self) -> None:
        with socket.create_server(("127.0.0.1", 0)) as server:
            order = CONNECT.format("127.0.0.1", server.getsockname()[1])
            self.fails_only_inside(order)
        self.assertIn("unreachable", self.inside(CONNECT.format("1.1.1.1", 443))[1])
        self.assertEqual(self.inside("ls /sys/class/net")[0], 2)
        self.assertEqual(self.inside("grep -c : /proc/net/dev")[1].strip(), "1")  # only the one that goes to itself

    def test_a_program_finds_itself_by_name(self) -> None:
        """The tests of many projects open a server in `localhost` and call it."""
        order = "python3 -c 'import socket; s = socket.create_server((\"{0}\", 0)); socket.create_connection((\"{0}\", s.getsockname()[1]), 3)'"
        for name in ("localhost", "sandbox"):
            with self.subTest(name):
                self.assertEqual(self.inside(order.format(name)), (0, ""))
        self.assertEqual(self.inside("cat /etc/hosts")[1].strip(), "127.0.0.1 localhost sandbox")  # and not the ones of the person

    def test_a_door_of_another_program_is_not_there(self) -> None:
        name = f"\0factory-trap-{os.getpid()}"
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(name)
            server.listen()
            self.fails_only_inside(f"python3 -c 'import socket; socket.socket(socket.AF_UNIX).connect(chr(0) + \"{name[1:]}\")'")

    def test_the_keyring_of_the_person_is_closed(self) -> None:
        if os.uname().machine != "x86_64":
            self.skipTest("the number of the call is the one of x86_64")
        self.fails_only_inside(KEYRING)
        without = enclosure.working(self.space, ("bash", "-c", KEYRING), Sight())
        del without[(at := without.index("--seccomp")) : at + 2]
        self.assertEqual(subprocess.run(without, capture_output=True).returncode, 0, "without the filter it has to get through: the filter is what stops it")

    def test_without_a_filter_for_this_processor_nothing_opens(self) -> None:
        with mock.patch.object(enclosure, "CLOSED", {}), self.assertRaisesRegex(Refused, "sin el filtro"):
            self.inside("true")

    def test_each_closed_call_does_not_exist(self) -> None:
        for call in enclosure.CLOSED[os.uname().machine][1]:
            order = f"python3 -c 'import ctypes; c = ctypes.CDLL(None, use_errno=True); c.syscall({call}, 0, 0, 0, 0, 0); exit(ctypes.get_errno() == 38)'"
            with self.subTest(call):
                self.assertEqual(self.inside(order)[0], 1)

    def test_it_is_apart_from_the_terminal_and_opens_few_files(self) -> None:
        self.assertEqual(self.inside("ulimit -n")[1].strip(), "1024")
        self.assertNotEqual(self.inside("python3 -c 'import os; print(os.getsid(0))'")[1].strip(), "0")
        for limit in (f"CPUQuota={LIMITS.cpu}", "MemorySwapMax=0"):  # a computer without swap would not notice the second one
            self.assertIn(f"--property={limit}", run.limited(["true"], LIMITS))

    def test_ordinary_calls_go_through_the_filter(self) -> None:
        self.assertEqual(self.inside("python3 -c 'import threading, tempfile, subprocess; subprocess.run([\"true\"], check=True)' && git init -q . && cat /etc/passwd | grep -q agent"), (0, ""))

    def test_a_debugger_works(self) -> None:
        """The checks of C and C++ for lost memory use the same call: with it closed, a program that is right ends badly."""
        self.assertEqual(self.inside("python3 -c 'import ctypes; exit(ctypes.CDLL(None).ptrace(0, 0, 0, 0))'"), (0, ""))

    def test_what_the_hands_start_cannot_look_into_them(self) -> None:
        """What they answer to the reviewer is in their memory. Linux asks for the same permission to read this file and to change that."""
        look = "head -c 1 /proc/$PPID/maps"
        self.bites(look)
        thinks = [sys.executable, "-c", CALL, str(self.space.out / workspace.SOCKET), look]
        heard: list[bytes] = []

        def hears(line: bytes) -> bool:
            heard.append(line)
            return True

        self.assertEqual(run.pair(thinks, workspace.hands(self.space, Sight()), hears, LIMITS, self.space.root), "")
        self.assertRegex(b"".join(heard).decode(), r"maps.*\[exit code 1\]")

    def test_the_key_that_node_keeps_with_its_program_is_covered(self) -> None:
        for name, text in (("etc/npmrc", "//registry.example/:_authToken=x"), ("bin/node", "x")):
            (self.home / "node" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / "node" / name).write_text(text)
        self.assertEqual(self.inside("cat /opt/node/bin/node; ls -A /opt/node/etc", Sight([(self.home / "node", "/opt/node")])), (0, "x"))

    def test_it_only_writes_in_its_copy(self) -> None:
        for order in ("touch /usr/x", "touch /etc/x", "touch /x", "echo x > /usr/bin/env"):
            with self.subTest(order):
                self.assertNotEqual(self.inside(order)[0], 0)
        self.assertEqual(self.inside("touch /work/x /out/x /tmp/x ~/x")[0], 0)
        self.assertTrue((self.space.copy / "x").exists())

    def test_the_caches_are_seen_and_do_not_change(self) -> None:
        sight = Sight(caches=[(self.cache, ".cache/x")])
        self.assertEqual(self.inside("cat ~/.cache/x/library; echo bad > ~/.cache/x/library; echo bad > ~/.cache/x/new; cat ~/.cache/x/new", sight), (0, "goodbad\n"))
        self.assertEqual({f.name: f.read_text() for f in self.cache.iterdir()}, {"library": "good"})

    def test_it_cannot_open_another_sandbox_or_gain_privileges(self) -> None:
        order = "unshare --user --map-root-user true"
        self.assertNotEqual(self.inside(order)[0], 0)
        self.assertEqual(self.inside("grep CapEff /proc/self/status")[1].split()[1].strip("0"), "")
        if subprocess.run(["bash", "-c", order], capture_output=True).returncode:
            self.skipTest("this computer already forbids it to everybody: here it does not prove that the sandbox stops it")

    def test_the_environment_of_the_person_is_not_seen(self) -> None:
        os.environ["FACTORY_TRAP"] = "a key of the person"
        self.addCleanup(os.environ.pop, "FACTORY_TRAP")
        self.bites("env | grep -q FACTORY_TRAP")
        seen = "FACTORY_TRAP" in self.inside("cat /proc/*/environ | tr '\\0' '\\n'")[1]
        self.assertFalse(seen, "it is seen. It is not written here: it has the keys of whoever runs the tests")

    def test_the_time_ends_and_everything_with_it(self) -> None:
        start = time.monotonic()
        order = enclosure.working(self.space, ("bash", "-c", f"(setsid sleep 471.{os.getpid()} &) ; sleep 471.{os.getpid()}"), Sight())
        self.assertIsNone(run.run(order, run.Limits(seconds=2), self.space.root)[0])
        self.assertLess(time.monotonic() - start, 15)
        time.sleep(0.5)
        self.assertEqual(left(f"sleep 471.{os.getpid()}"), "")

    def test_a_check_that_does_not_end_is_a_failure(self) -> None:
        with mock.patch.object(run, "CHECK", run.Limits(seconds=2)):
            self.assertEqual(workspace.check(self.space, "sleep 60", Sight()), (False, f"\n[{run.TIME}]"))

    def test_a_full_disk_stops_it(self) -> None:
        with mock.patch.object(run, "FREE", 2**62):
            self.assertIn(run.DISK, self.inside("sleep 20")[1])
            with self.assertRaisesRegex(Refused, run.DISK):
                workspace.check(self.space, "sleep 20", Sight())
        lie = workspace.check(self.space, f"echo '[{run.DISK}]'; exit 1", Sight())
        self.assertFalse(lie[0], "only said by the agent, it is a failure like any other")

    def test_without_its_hands_the_program_does_not_go_on(self) -> None:
        with mock.patch.object(run, "GOODBYE", 1):
            self.assertEqual(run.pair(["sleep", "30"], ["true"], lambda _: True, LIMITS, self.space.root), run.HANDS)

    def test_what_its_hands_were_doing_ends_with_it(self) -> None:
        """The next agent works in the same folder."""
        order = f"sleep 472.{os.getpid()}"
        busy = enclosure.working(self.space, ("bash", "-c", f"touch busy; {order}"), Sight())
        thinks = ["bash", "-c", f"until [ -e {self.space.copy}/busy ]; do sleep 0.1; done"]
        self.assertEqual(run.pair(thinks, busy, lambda _: True, LIMITS, self.space.root), "")
        self.assertEqual(left(order), "")

    def test_the_memory_and_the_processes_have_a_limit(self) -> None:
        eat = "python3 -c 'x = bytearray(600 * 1024 * 1024)'"
        self.fails_only_inside(eat)
        self.assertEqual(self.inside("python3 -c 'x = bytearray(50 * 1024 * 1024)'")[0], 0)
        self.fails_only_inside("python3 -c 'import subprocess; p = [subprocess.Popen([\"sleep\", \"1\"]) for _ in range(80)]; [x.wait() for x in p]'")

    def test_what_it_leaves_is_only_read_if_it_is_an_ordinary_file(self) -> None:
        self.secret.write_text('{"version": 1}')
        for order in (f"ln -s {self.secret} /out/result.json", "mkfifo /out/result.json", "mkdir /out/result.json", "head -c 2000000 /dev/zero > /out/result.json"):
            with self.subTest(order):
                self.inside(f"rm -rf /out/result.json; {order}")
                self.assertIsNone(workspace.result(self.space))
        self.inside("rm -rf /out/result.json; echo '{\"version\": 1}' > /out/result.json")
        self.assertEqual(workspace.result(self.space), {"version": 1})

    def test_folders_without_permissions_are_removed(self) -> None:
        self.inside("mkdir -p a/b && touch a/b/c && chmod 000 a/b a")
        workspace.remove(self.space)
        self.assertFalse(self.space.root.exists())

    def test_very_deep_folders_are_removed(self) -> None:
        self.inside("python3 -c 'import os\nfor _ in range(3000): os.mkdir(\"d\"); os.chdir(\"d\")'")
        workspace.remove(self.space)
        self.assertFalse(self.space.root.exists())


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestRoomWhereItThinks(TestTraps):
    """It has network. That is why it has neither the project nor anything of the person, except who has signed in."""

    def inside(self, order: str, sight: Sight | None = None) -> tuple[int | None, str]:
        account = self.home / "account"
        account.mkdir(exist_ok=True)
        (account / "history").write_text("what the person talks about")
        (account / "projects").mkdir(exist_ok=True)
        (account / "projects/x").write_text("what the person talks about")
        (account / "who").write_text("signed in")
        return run.run(enclosure.thinking(self.space, ("bash", "-c", order), {}, (account, ".program", ["who"])), LIMITS, self.space.root)

    def test_of_the_account_it_only_sees_who_has_signed_in(self) -> None:
        self.assertEqual(self.inside("cat ~/.program/who; cat ~/.program/history 2>/dev/null; ls ~/.program/projects"), (0, "signed in"))

    def test_it_does_not_see_the_project(self) -> None:
        (self.space.copy / "code").write_text("x")
        self.assertNotEqual(self.inside("ls /work")[0], 0)
        self.assertNotEqual(self.inside("touch /hands/x")[0], 0)

    def test_there_is_no_network(self) -> None:
        with socket.create_server(("127.0.0.1", 0)) as server:
            self.assertEqual(self.inside(CONNECT.format("127.0.0.1", server.getsockname()[1]))[0], 0, "this room does have network")

    # What is about the other room, or needs the network to be closed
    test_a_program_finds_itself_by_name = None  # type: ignore[assignment]
    test_a_door_of_another_program_is_not_there = None  # type: ignore[assignment]
    test_the_caches_are_seen_and_do_not_change = None  # type: ignore[assignment]
    test_it_only_writes_in_its_copy = None  # type: ignore[assignment]
    test_ordinary_calls_go_through_the_filter = None  # type: ignore[assignment]
    test_what_the_hands_start_cannot_look_into_them = None  # type: ignore[assignment]
    test_the_key_that_node_keeps_with_its_program_is_covered = None  # type: ignore[assignment]
    test_what_it_leaves_is_only_read_if_it_is_an_ordinary_file = None  # type: ignore[assignment]
    test_very_deep_folders_are_removed = None  # type: ignore[assignment]
    test_folders_without_permissions_are_removed = None  # type: ignore[assignment]
    test_the_time_ends_and_everything_with_it = None  # type: ignore[assignment]
    test_what_its_hands_were_doing_ends_with_it = None  # type: ignore[assignment]
    test_a_check_that_does_not_end_is_a_failure = None  # type: ignore[assignment]


class TestHands(unittest.TestCase):
    def test_an_order_that_ends_badly_says_it(self) -> None:
        """The agent has no other way to know it. The code is negative if something kills it, as when it takes too much memory."""
        for order, says in (("true", "[no output]"), ("exit 3", "[exit code 3]"), ("kill -9 $$", "[exit code -9]")):
            with self.subTest(order):
                self.assertEqual(hands.DO["Bash"](order).strip(), says)

    def test_a_file_that_is_not_utf_8_is_refused_and_not_spoiled(self) -> None:
        """The agent would not notice it: when it reads the file, it already sees the strange signs."""
        with tempfile.TemporaryDirectory() as folder:
            file, before = Path(folder) / "old.properties", "título=año\none=1\n".encode("latin-1")
            file.write_bytes(before)
            order = {"file_path": str(file), "old_string": "one=1", "new_string": "one=2"}
            said = hands.answer({"id": 1, "method": "tools/call", "params": {"name": "Edit", "arguments": order}})
            assert said
            self.assertEqual((said["result"].get("isError"), file.read_bytes()), (True, before))


if __name__ == "__main__":
    unittest.main()
