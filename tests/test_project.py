"""`factory project`, from outside."""

import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from tests.example import GOOD, NO_SANDBOX, ROOT, SANDBOX, Example

SETTINGS = ".config/project-factory/projects/greeter.toml"


@unittest.skipUnless(SANDBOX, NO_SANDBOX)
class TestProject(Example):
    def test_it_writes_what_the_agents_will_see_outside_the_project(self) -> None:
        said = self.factory("project")
        self.assertIn("greeter está listo", said)
        self.assertNotIn("sin PR", said)
        text = (self.home / SETTINGS).read_text(encoding="utf-8")
        self.assertIn('caches = [".cache/uv", ".npm"]', text)
        self.assertEqual(self.git("status", "--short"), "")
        self.assertIn("Uso los ajustes que ya había", self.factory("project"))

    def test_a_program_outside_usr_is_seen_if_the_project_needs_it(self) -> None:
        self.write({"26.1/bin/node": "#!/bin/sh\necho node of example\n", "26.1/include/node/node.h": ""}, self.home)
        (self.home / "26.1/bin/node").chmod(0o755)
        (self.home / "node").symlink_to("26.1")
        self.env["PATH"] = f"{self.home}/node/bin:{self.home}/bin:/usr/bin"
        for sign in ("package.json", "openspec/schemas/rpi/openspec.sh"):
            with self.subTest(sign):
                self.write({sign: "{}", "verify.sh": '[ "$(node)" = "node of example" ]\n'})
                self.save("it needs node")
                self.factory("project")
                self.assertIn(f"{self.home}/node:/opt/node", (self.home / SETTINGS).read_text(encoding="utf-8"))
                (self.home / SETTINGS).unlink()
                self.git("rm", "--quiet", sign)

    def test_the_node_of_fnm_is_the_one_that_stays(self) -> None:
        """Each terminal has its own link to it, that goes away with the terminal."""
        real = "fnm/node-versions/v26/installation"
        self.write({f"{real}/bin/node": "#!/bin/sh\necho ok\n", f"{real}/include/node/node.h": "", "fnm_multishells/note": ""}, self.home)
        (self.home / real / "bin/node").chmod(0o755)
        (self.home / "fnm_multishells/1").symlink_to(self.home / real)
        self.write({"package.json": "{}", "verify.sh": '[ "$(node)" = ok ]\n'})
        self.save("it needs node")
        self.env["PATH"] = f"{self.home}/fnm_multishells/1/bin:{self.home}/bin:/usr/bin"
        self.factory("project")
        self.assertIn(f"{self.home}/{real}:/opt/node", (self.home / SETTINGS).read_text(encoding="utf-8"))

    def test_a_program_in_a_shared_folder_only_shows_itself(self) -> None:
        self.write({".ssh/id": "secret", ".cargo/credentials.toml": "secret", "go/secret": "secret", "pyproject.toml": ""}, self.home)
        self.write({"pyproject.toml": "", "verify.sh": '[ "$(uv)" = ok ] && [ ! -e /opt/uv/.ssh ] && [ ! -e /opt/uv/credentials.toml ] && [ ! -e /opt/uv/secret ]\n'})
        self.save("it needs uv")
        (self.home / "uv").symlink_to(self.home)
        for folder in ("bin", ".local/bin", ".cargo/bin", "go/bin", "uv/bin"):
            with self.subTest(folder):
                (self.home / SETTINGS).unlink(missing_ok=True)
                tool = self.home / folder / "uv"
                if folder != "uv/bin":
                    self.write({f"{folder}/uv": "#!/bin/sh\necho ok\n"}, self.home)
                    tool.chmod(0o755)
                self.env["PATH"] = f"{self.home}/{folder}:{self.home}/bin:/usr/bin"
                self.assertIn("greeter está listo", self.factory("project"))
                self.assertIn(f'"{tool}:/opt/uv/bin/uv"', (self.home / SETTINGS).read_text(encoding="utf-8"))
                self.assertIn("Uso los ajustes que ya había", self.factory("project"))
                (self.home / SETTINGS).unlink()

    def test_a_program_that_needs_its_folder_has_it_wherever_it_is(self) -> None:
        """Each way of installing has its own names: the folder is known by what is in it, and one of work is not shown for its name."""
        for sign, tool, inside, shown in (("package.json", "node", "include/node/node.h", True), ("pom.xml", "java", "release", True),
                                          ("package.json", "node", ".env", False), ("pom.xml", "java", ".env", False)):  # fmt: skip
            for place, path in ((f"{tool}/bin", f"{tool}/bin"), ("tools/x-17/bin", "tools/x-17/bin"), ("brew/Cellar/x/1/bin", "brew/bin")):
                with self.subTest(tool, inside=inside, path=path):
                    self.setUp()
                    root = f"{self.home}/{place.removesuffix('/bin')}"
                    self.write({f"{place}/{tool}": "#!/bin/sh\necho ok\n", f"{root}/{inside}": ""}, self.home)
                    (self.home / place / tool).chmod(0o755)
                    if path != place:
                        (self.home / path).mkdir(parents=True)
                        (self.home / path / tool).symlink_to(self.home / place / tool)
                    self.write({sign: "{}", "verify.sh": f'[ "$({tool})" = ok ] && [ {"" if shown else "!"} -e /opt/{tool}/{inside} ]\n'})
                    self.save("it needs it")
                    self.env["PATH"] = f"{self.home}/{path}:{self.home}/bin:/usr/bin"
                    self.assertIn("greeter está listo", self.factory("project"))

    @unittest.skipUnless(shutil.which("uv") and shutil.which("uvx"), "it needs the real ones")
    def test_uvx_finds_uv(self) -> None:
        """The real ones: `uvx` starts the `uv` that is next to it, and its installer leaves both in a folder that has much more."""
        for folder in (".local/bin", ".cargo/bin"):
            with self.subTest(folder):
                self.setUp()
                (self.home / folder).mkdir(parents=True)
                for name in ("uv", "uvx"):
                    shutil.copy(os.path.realpath(shutil.which(name) or ""), self.home / folder / name)
                self.write({"pyproject.toml": "", "verify.sh": "[ $(command -v uvx) = /opt/uv/bin/uvx ] && uv --version && uvx --version\n"})
                self.save("it needs both")
                self.env["PATH"] = f"{self.home}/{folder}:{self.home}/bin:/usr/bin"
                self.assertIn("greeter está listo", self.factory("project"))

    def test_it_says_what_it_watches_of_the_check(self) -> None:
        """No list knows every tool: who sees that something is missing can write a command that names it."""
        self.assertIn("vigilo la orden y verify.sh. Si una fase lo cambia, te pregunto", self.factory("project"))
        self.write({"AGENTS.md": "- **Verify command:** `true`\n"})
        self.save("nothing to name")
        self.assertIn("vigilo la orden. Si una fase lo cambia", self.factory("project"))

    def test_guessed_settings_are_checked_before_running_anything(self) -> None:
        self.write({".ssh/id": "#!/bin/sh\necho secret\n"}, self.home)
        (self.home / ".ssh/id").chmod(0o755)
        (self.home / "bin/uv").symlink_to(self.home / ".ssh/id")
        self.write({"pyproject.toml": "", "verify.sh": "echo RAN_INSIDE; exit 1\n"})
        self.save("it needs uv")
        said = self.factory("project", fails=True)
        self.assertIn("tu carpeta personal entera, o tus claves", said)
        self.assertNotIn("RAN_INSIDE", said)
        self.assertFalse((self.home / SETTINGS).exists())

    def test_the_python_that_uv_downloads_is_seen(self) -> None:
        self.write({"pyproject.toml": "", "verify.sh": "cat ~/.local/share/uv/python/cpython-3.12/bin/python\n"})
        self.save("it needs that python")
        self.write({".local/share/uv/python/cpython-3.12/bin/python": "one"}, self.home)
        self.assertIn("greeter está listo", self.factory("project"))
        (self.home / SETTINGS).unlink()
        self.git("rm", "--quiet", "pyproject.toml")
        self.save("it does not need it")
        self.factory("project", fails=True)
        self.assertNotIn("uv/python", (self.home / SETTINGS).read_text(encoding="utf-8"))

    def test_the_bubblewrap_that_is_used_is_the_one_that_is_found(self) -> None:
        """The one of `/usr/bin` may be too old, and the person has another one before it."""
        self.write({"bin/bwrap": f'#!/bin/sh\necho used >> {self.home}/bwrap.log\nexec /usr/bin/bwrap "$@"\n'}, self.home)
        (self.home / "bin/bwrap").chmod(0o755)
        self.assertIn("greeter está listo", self.factory("project"))
        self.assertGreater((self.home / "bwrap.log").read_text(encoding="utf-8").count("used"), 1, "to look at it, and to open the sandbox")
        self.write({"bin/bwrap": "#!/bin/sh\necho 'bwrap: setting up uid map: Permission denied' >&2; exit 1\n"}, self.home)
        said = self.factory("project", fails=True)
        self.assertRegex(said, r"(?s)0\.11 o posterior.*AppArmor.*setting up uid map")

    def test_the_example_uses_the_programs_of_the_person(self) -> None:
        self.write({"mine/bwrap": f'#!/bin/sh\necho used >> {self.home}/bwrap.log\nexec /usr/bin/bwrap "$@"\n'}, self.home)
        (self.home / "mine/bwrap").chmod(0o755)
        self.assertEqual(self.example(f"{self.home}/mine:{os.environ['PATH']}").returncode, 0)
        self.assertGreater((self.home / "bwrap.log").read_text(encoding="utf-8").count("used"), 4, "not only to look at whether it is there")

    def test_an_example_that_cannot_run_does_not_end_as_if_it_had(self) -> None:
        self.write({"mine/bwrap": "#!/bin/sh\necho 'bwrap: Permission denied' >&2; exit 1\n"}, self.home)
        (self.home / "mine/bwrap").chmod(0o755)
        done = self.example(f"{self.home}/mine:{os.environ['PATH']}")
        self.assertEqual(done.returncode, 77, "the usual code of what could not be tried")
        self.assertRegex(done.stderr, "(?s)it has not been run.*Permission denied")

    def example(self, path: str) -> "subprocess.CompletedProcess[str]":
        env = {key: value for key, value in self.env.items() if key != "CI"} | {"PATH": path, "PYTHONPATH": ""}
        return subprocess.run([sys.executable, str(ROOT / "examples/demo.py")], capture_output=True, text=True, env=env)

    def test_without_a_remote_it_does_not_speak_of_one(self) -> None:
        self.git("rm", "-r", "--quiet", ".agents")
        self.save("without the harness")
        self.assertIn("en la rama main del remoto, que es la que miro: si lo tienes sin subir, súbelo", self.factory("project", fails=True))
        self.git("remote", "remove", "origin")
        said = self.factory("project", fails=True)
        self.assertIn("no tiene project-harness 4.0 en la rama main. Falta .agents/", said)
        self.assertNotIn("remoto", said)

    def test_the_example_says_what_is_missing_in_one_line(self) -> None:
        for name, text in (("gitleaks", "#!/bin/sh\necho 'unknown command' >&2; exit 1\n"), ("socat", "")):
            with self.subTest(name):
                self.setUp()
                tools = self.home / "tools"
                tools.mkdir()
                for tool in ("git", "bwrap", "systemd-run", "true", "socat", "gitleaks"):
                    if tool != name and (found := shutil.which(tool)):
                        (tools / tool).symlink_to(found)
                if text:
                    self.write({name: text}, tools)
                    (tools / name).chmod(0o755)
                done = self.example(str(tools))
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn({"gitleaks": "8.19 o posterior", "socat": "socat is missing"}[name], done.stderr)
                self.assertNotIn("Traceback", done.stderr)

    def test_what_is_downloaded_later_is_seen_without_changing_the_settings(self) -> None:
        self.agent(*GOOD)
        self.write({"verify.sh": '[ "$npm_config_offline" = true ] && [ "$UV_OFFLINE" = 1 ] && cat ~/.npm/library\n'})
        self.save("it needs a library")
        for order in (("project",), ("start", "greet")):
            said = self.factory(*order, fails=True)
            self.assertIn("pasa tú esa orden una vez en tu terminal", said)
            self.assertIn("sin «node_modules» ni «.venv»", said)
            self.assertIn("library: No such file", said)
        self.write({".npm/library": ""}, self.home)
        self.assertIn("greeter está listo", self.factory("project"))
        self.assertIn("PR abierta", self.factory("start", "greet"))

    def test_a_gitleaks_that_is_too_old_is_said_before_an_agent_works(self) -> None:
        self.agent(*GOOD)
        (self.home / "bin/gitleaks").unlink()
        self.write({"bin/gitleaks": "#!/bin/sh\necho 'Error: unknown command \"dir\"' >&2; exit 1\n"}, self.home)
        (self.home / "bin/gitleaks").chmod(0o755)
        for order in (("project",), ("start", "greet")):
            self.assertIn("8.19 o posterior: Error: unknown command", self.factory(*order, fails=True))
        self.assertEqual(self.asked(), [])

    def test_without_a_private_remote_it_says_where_the_work_stays(self) -> None:
        for how in ("none", "public", "another place"):
            with self.subTest(how):
                self.setUp()
                self.agent(*GOOD)
                self.hub(visibility="PUBLIC" if how == "public" else "PRIVATE", stranger=how == "another place")
                if how == "none":
                    self.git("remote", "remove", "origin")
                said = self.factory("project")
                self.assertIn("se queda en este equipo, sin PR", said)
                self.assertIn("greeter está listo", said)
                said = self.factory("start", "greet")
                self.assertLess(said.index("se queda en este equipo, sin PR"), said.index("El agente está trabajando"))
                self.assertIn({"none": "no tiene un remoto en GitHub", "public": "no es privado"}.get(how, "«gh» no tiene sesión"), said)
                self.assertIn("+++ b/hello.txt", self.follow(said))

    def test_with_github_and_without_a_session_nobody_works(self) -> None:
        self.prepare()
        self.agent(*GOOD)
        self.write({"bin/gh": "#!/bin/sh\necho To get started, please run: gh auth login >&2; exit 4\n"}, self.home)
        for address in ("https://github.invalid/example/greeter.git", "git@github.invalid:example/greeter.git"):
            self.git("remote", "set-url", "origin", address)
            for order in (("project",), ("start", "greet")):
                with self.subTest(address=address, order=order):
                    self.assertIn("gh auth login", self.factory(*order, fails=True))
        self.assertEqual(self.asked(), [])

    def test_it_says_what_is_wrong(self) -> None:
        self.write({"verify.sh": "echo it needs a library; exit 1\n"})
        self.save("it fails")
        self.assertIn("it needs a library", self.factory("project", fails=True))
        self.write({"AGENTS.md": "# Rules\n"})
        self.save("no verify command")
        self.assertIn("no dice con qué orden se comprueba", self.factory("project", fails=True))

    def test_the_main_branch_is_not_the_one_where_the_person_is(self) -> None:
        self.git("checkout", "--quiet", "-b", "half-done")
        self.factory("project")
        self.assertIn('main = "main"', (self.home / SETTINGS).read_text(encoding="utf-8"))
        (self.home / SETTINGS).unlink()
        self.git("branch", "--move", "main", "trunk")
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assertIn("No sé cuál es la rama principal", self.factory("project", fails=True))
        self.assertFalse((self.home / SETTINGS).exists())
        self.git("update-ref", "-d", "refs/heads/trunk")
        self.assertIn("haz un primer commit", self.factory("project", fails=True))

    def test_the_settings_of_another_project_do_not_stop_this_one(self) -> None:
        self.prepare()
        self.write({"a.toml": 'path = "/a"\nmain = "main"\nsee = ["/gone:/opt/x"]\n', "b.toml": "broken ["}, (self.home / SETTINGS).parent)
        self.assertIn("greeter está listo", self.factory("project"))

    def test_a_mistake_in_the_settings_is_said_and_not_something_else(self) -> None:
        self.prepare()
        file = self.home / SETTINGS
        before = file.read_text(encoding="utf-8")
        for wrong in (f'{before}see = ["~/tools:/opt/tools]\n', before.replace('greeter"', "greeter")):
            for order in (("project",), ("start", "greet")):
                with self.subTest(wrong=wrong, order=order):
                    file.write_text(wrong, encoding="utf-8")
                    said = self.factory(*order, fails=True)
                    if "see" in wrong or order == ("project",):
                        self.assertRegex(said, "No entiendo los ajustes de .*greeter.toml: .*line")
        file.write_text('path = "/another/greeter"\nmain = "main"\n', encoding="utf-8")
        said = self.factory("project", fails=True)
        self.assertIn("Ya hay otro proyecto que se llama greeter, en /another/greeter: cámbiale el nombre a esta carpeta, o borra", said)

    def test_two_folders_with_the_same_name_do_not_share_their_settings(self) -> None:
        """What is taken is the name of the settings, which is not always written as the one of the folder."""
        self.project = self.project.rename(self.home / "My_Shop")
        self.write({"my-shop.toml": 'path = "/another/My_Shop"\nmain = "main"\n'}, (self.home / SETTINGS).parent)
        self.assertIn("Ya hay otro proyecto que se llama my-shop, en /another/My_Shop", self.factory("project", fails=True))

    def test_without_preparing_nothing_starts(self) -> None:
        self.assertIn("factory project", self.factory("start", "greet", fails=True))

    def test_the_whole_home_folder_is_never_shown(self) -> None:
        self.prepare()
        file = self.home / SETTINGS
        for more in (f'see = ["{self.home}:/opt/x"]', f'see = ["{self.home.parent}:/opt/x"]', 'caches = ["."]'):
            with self.subTest(more):
                before = file.read_text(encoding="utf-8")
                file.write_text(f"{before}{more}\n", encoding="utf-8")
                self.assertIn("tu carpeta personal entera", self.factory("start", "greet", fails=True))
                file.write_text(before, encoding="utf-8")

    def test_a_link_does_not_show_what_is_never_shown(self) -> None:
        """Neither one that leads there, nor when the keys or their folder are links, because the person keeps them in another place."""
        self.prepare()
        file = self.home / SETTINGS
        before = file.read_text(encoding="utf-8")
        self.write({".ssh/id": "", "mine/aws/id": "", "away/id": ""}, self.home)
        for name, to in (("house", "."), ("keys", ".ssh"), ("key", ".ssh/id"), (".aws", "mine/aws"), (".ssh/other", "away/id")):
            (self.home / name).symlink_to(self.home / to)
        for shown in ("house", "keys", "key", ".aws/id", "mine", ".ssh/other"):
            with self.subTest(shown):
                file.write_text(f'{before}see = ["~/{shown}:/opt/x"]\n', encoding="utf-8")
                self.assertIn("tu carpeta personal entera, o tus claves", self.factory("project", fails=True))

    def test_the_keys_of_the_person_and_what_it_does_not_know_are_refused(self) -> None:
        self.prepare()
        file = self.home / SETTINGS
        before = file.read_text(encoding="utf-8")
        self.write({
            ".ssh/id": "", ".cargo/credentials.toml": "", ".netrc": "", ".git-credentials": "", ".npmrc": "", ".pypirc": "",
            ".docker/config.json": "", ".config/git/credentials": "", ".config/gcloud/credentials": "", ".pgpass": "",
            ".azure/tokens": "", ".password-store/a": "", ".local/share/keyrings/login": "", "tools/x": "", "away/key": "",
            ".m2/settings.xml": "", ".m2/repository/x": "", ".gradle/gradle.properties": "", ".gradle/caches/x": "", ".cache/huggingface/token": "",
            ".composer/auth.json": "", ".gem/credentials": "", ".nuget/NuGet/NuGet.Config": "", ".local/share/uv/credentials/x": "", ".cargo/registry/x": "",
        }, self.home)
        for more, why in (
            ('see = ["~/.ssh:/opt/x"]', "tus claves"), ('see = ["~/.ssh/id:/opt/x"]', "tus claves"), ('caches = [".claude"]', "tus claves"),
            ('see = ["~/.cargo:/opt/x"]', "tus claves"), ('see = ["~/.cargo/credentials.toml:/opt/x"]', "tus claves"),
            ('see = ["~/.netrc:/opt/x"]', "tus claves"), ('see = ["~/.git-credentials:/opt/x"]', "tus claves"),
            ('see = ["~/.npmrc:/opt/x"]', "tus claves"), ('see = ["~/.pypirc:/opt/x"]', "tus claves"),
            ('see = ["~/.docker:/opt/x"]', "tus claves"), ('see = ["~/.config/git:/opt/x"]', "tus claves"),
            ('see = ["~/.config/gcloud:/opt/x"]', "tus claves"), ('see = ["~/.pgpass:/opt/x"]', "tus claves"),
            ('see = ["~/.azure:/opt/x"]', "tus claves"), ('see = ["~/.password-store:/opt/x"]', "tus claves"),
            ('see = ["~/.local/share/keyrings:/opt/x"]', "tus claves"),
            *((f'caches = ["{name}"]', "tus claves") for name in (".m2", ".gradle", ".cache", ".composer", ".gem", ".nuget", ".local/share/uv")),
            ("sees = []", "no conozco sees"), ('[build]\nmodle = "x"', "no conozco build.modle"),
            ('see = ["~/tools"]', "«~/tools» tiene que ser"), ('see = [""]', "«» tiene que ser"), ('see = ["~/tools:x"]', "tiene que ser"),
        ):  # fmt: skip
            with self.subTest(more):
                file.write_text(f"{before}{more}\n", encoding="utf-8")
                self.assertIn(why, self.factory("project", fails=True))
        for name in ("GNUPGHOME", "CLAUDE_CONFIG_DIR", "CARGO_HOME"):  # the person can have them in another place
            with self.subTest(name), mock.patch.dict(self.env, {name: f"{self.home}/away"}):
                file.write_text(f'{before}see = ["~/away:/opt/x"]\n', encoding="utf-8")
                self.assertIn("tus claves", self.factory("project", fails=True))
        file.write_text(f'{before}see = ["~/tools:/opt/tools"]\ncaches = [".m2/repository", ".gradle/caches", ".cargo/registry"]\n', encoding="utf-8")
        self.assertIn("greeter está listo", self.factory("project"))

    def test_the_version_is_the_one_of_the_package(self) -> None:
        about = "Metadata-Version: 2.1\nName: project-factory\nVersion: 7.8.9\n"
        self.write({"lib/project_factory-7.8.9.dist-info/METADATA": about}, self.home)
        self.env["PYTHONPATH"] += f":{self.home}/lib"
        self.assertEqual(self.factory("--version"), "factory 7.8.9\n")

    def test_what_an_agent_would_miss_is_said_here(self) -> None:
        self.write({".gitconfig": ""}, self.home)
        self.assertIn("con qué nombre firmar", self.factory("project", fails=True))
        (self.home / SETTINGS).unlink()
        self.git("rm", "--quiet", ".agents/skills/rpi-implement/SKILL.md")
        self.write({".gitconfig": "[user]\nname = Example\nemail = example@example.com\n"}, self.home)
        self.save("without the harness")
        self.assertIn("Falta .agents/skills/rpi-implement/SKILL.md", self.factory("project", fails=True))
        self.assertFalse((self.home / SETTINGS).exists(), "what the project needs is not known yet")


if __name__ == "__main__":
    unittest.main()
