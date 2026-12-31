# project-factory

[Español](README.es.md)

**You approve a plan once. Each phase arrives as a pull request: an agent builds it in a sandbox, your checks run in a clean copy, and another agent reviews it. When you merge it, the next phase starts.**

<img src="assets/cycle.svg" width="720" alt="You approve a plan. By itself, on your computer: an agent builds one phase, your checks run and another agent reviews. Then there is a pull request: you try it and merge it, and the next phase starts.">

It is for people who already plan with an agent, and whose only part in most pull requests is to say "it is merged, go on". This program says it for them. It never merges: that is always yours.

**Status:** first version, for Linux, and only with Claude Code. Your project needs [project-harness](https://github.com/josinhr/project-harness) and a private remote on GitHub. For now, the command and its pull requests speak Spanish.

## What is tested and what is not

Checked by the author on 31 December 2026, on a single computer with Arch Linux (x86_64):

- **Tested without real agents:** 320 automated tests, with a fake agent and a fake GitHub, and real sandbox, Git and secret scanning. They also pass on Ubuntu, in GitHub Actions.
- **Whether those tests notice a fault:** on 30 December, 60 faults were put in the code on purpose. The tests caught 38, and each of the other 22 has had its own test since then.
- **Tested with real agents, only once:** on 27 and 28 December, an earlier version of this code took the two phases of an example plan to their pull requests, with Claude Opus building and reviewing.
- **Not tested with real agents:** that merging starts the next phase, going on after you restart the computer or when your quota comes back, a project with npm dependencies, and the models that come by default (Sonnet builds and Opus reviews).
- **Not tested at all:** daily use on another distribution, `aarch64`, and large projects.

## See it work, without an account

The agent and GitHub in this example are fake. The sandbox, Git, the checks and the secret scan are real. It works in a temporary folder, takes about ten seconds and spends nothing. It needs Python 3.11, Git, `prlimit`, `bubblewrap` 0.11, `socat`, `gitleaks` 8.19, a session of systemd ([details](#what-you-need)) and 5 GB free in the temporary folder. If yours is smaller, use another one: `TMPDIR=/var/tmp python3 examples/demo.py`.

```sh
git clone https://github.com/josinhr/project-factory.git
cd project-factory
python3 examples/demo.py
```

The first agent writes `helo` instead of `hello`, and says that it is done. This is part of what comes out:

```text
$ factory start greet
Compruebo que el proyecto está bien antes de empezar
Fase 1 de 2: It says hello. El agente está trabajando
El agente ha acabado. Lo compruebo en una copia limpia
No vale: la comprobación no pasa en una copia limpia. Lo intenta otra vez
Fase 1 de 2: It says hello. El agente está trabajando
El agente ha acabado. Lo compruebo en una copia limpia
Otro agente la revisa
Subo la rama y dejo la PR
greet (greeter): fase 1 de 2, PR abierta: https://github.com/example/greeter/pull/1
  Te toca: mírala y, si GitHub no está en rojo, fusiónala, o pide un cambio con «factory fix "…"»
```

That is: the agent works, its work does not pass the check in a clean copy, it tries again, now it passes, another agent reviews it, and the pull request is open. "Te toca" means that it is your turn.

## What you need

| On your computer | |
|---|---|
| Linux with systemd | With your session open: it sets the limits of each agent, and the timer |
| Python 3.11 or later, and [uv](https://docs.astral.sh/uv/getting-started/installation/) | uv installs the command |
| Git, `socat` and `prlimit` (`util-linux`) | With `git config user.name` and `user.email` set: the commits carry that name, without your GPG or SSH signature. `socat` has to be the one of your distribution, in `/usr/bin` |
| [`bubblewrap`](https://github.com/containers/bubblewrap) 0.11 or later | The sandbox. Ubuntu 24.04 has an older one. The first one in your `PATH` is used |
| [`gitleaks`](https://github.com/gitleaks/gitleaks/releases) 8.19 or later | It looks for keys before anything is pushed. Debian 13, Ubuntu 24.04 and Ubuntu 26.04 have an older one |
| [`gh`](https://github.com/cli/cli#installation), after `gh auth login` | The pull requests. `GH_TOKEN` is not enough: the timer does not have it |
| [Claude Code](https://code.claude.com/docs/en/setup), after signing in with your subscription | It uses that account. `ANTHROPIC_API_KEY` does not reach the agents, and with only that key it does not start |
| `notify-send`, if you want desktop notices | In Debian and Ubuntu, the package is `libnotify-bin` |

| In your project | |
|---|---|
| [project-harness](https://github.com/josinhr/project-harness) 4.0 | It brings the format of the plans, the guides that the agents read and, in `AGENTS.md`, the line that says which command checks everything |
| A private remote on GitHub, called `origin` | Nothing is pushed to a public one. Without a private one, the first phase stays in a branch on your computer, without a pull request, and it stops there |

If your check uses OpenSpec, as project-harness does, it also needs Node.js 22.20 or later.

## Quick start

1. Install it:

   ```sh
   uv tool install git+https://github.com/josinhr/project-factory
   ```

   If uv says that its folder is not in your `PATH`, run `uv tool update-shell`. Later, `uv tool upgrade project-factory` updates it.

2. Put project-harness in your project, as its README says, and push it to the main branch. Your verify command will run in clean copies, without `node_modules` or `.venv`, so it has to install what it needs, as `npm ci && …` and `uv run …` do. Run it once in your terminal: agents have no internet, and they use what uv and npm have already downloaded. Then:

   ```sh
   factory project    # it runs your checks in the sandbox, without an agent
   ```

3. Open Claude Code in your project, and plan with `/rpi-plan <what you want>`. When you approve the plan, ask it to commit it **in the main branch**, and push it. The factory only reads the plan there, and the branches `<change>-1`, `<change>-2`… are its own: if `<change>-1` already exists, it does not start.

4. Start it. `<change>` is the name of its folder in `openspec/changes/`:

   ```sh
   factory start <change>
   ```

The first phase is done in that terminal, and if you close it, it goes on by itself in a few minutes. While a plan is open, a systemd user timer checks every 3 minutes whether you have merged. A desktop notice says when it is your turn.

| You want to | |
|---|---|
| see how it is going | `factory status` |
| try the pull request | under «Más detalle», at the end of its text, are the command that brings it to your folder and the ones to try it |
| go on with the next phase | merge it on GitHub |
| change something | `factory fix "the notice, shorter"` |
| answer a question | `factory answer 1`, or in your own words, when it says so |
| stop, without losing anything | `factory stop`, and later `factory start <change>` |

## What an agent can and cannot do

- **It sees** a copy of your project with its history, `/usr`, the caches of uv and npm, and what its settings show.
- **It does not see** your keys, your other projects or the rest of your home folder. What it runs has no internet.
- **It cannot** touch your folder or your branches, push, merge, or change its limits: one hour, 4 GB of memory, 4 processors, 512 processes, 400 turns, and work that would cost 15 dollars with the API. With your subscription, nobody pays those dollars.
- **You are asked first** if it changes the plan that you approved, or a file that runs by itself or gives orders to agents, such as a workflow, a hook or `AGENTS.md`. Also if it changes how the project is checked: your verify command, the files that it names, and the ones that its tools look for, such as a `Makefile` or the scripts of `package.json`. `factory project` says which ones they are.

After two failed attempts it stops and asks you.

## What it does not stop, and what it does not do

- **GitHub Actions run before you look.** When the branch is pushed, the workflows that your project already had run with the code of the phase, with internet and with their secrets. A change in a workflow is a question; a change in a program that they start is not.
- **It does not push to a public repository.** For now, only to a private one.
- **It does not take screenshots.** The agents have no browser. If something changes on a screen, the agent is told to say it in words and to warn you that nobody has looked at it: look at it yourself.
- **It does not read the comments on GitHub, or fix what fails there.** If a check is in red, it tells you and does not tell you to merge. Ask for the fix with `factory fix`.
- **It does not solve conflicts.** If the pull request conflicts with the main branch, solve it yourself in the pull request, or close it and choose «Hacerla otra vez», which does the phase again. `factory fix` does not know what has changed in the main branch.
- **It does not see every key.** gitleaks does not look inside what is compressed, such as a zip, and it can miss one in a line of more than 100,000 letters.
- **An agent can write tests that always pass.** The reviewer looks for that, and it can also be wrong: look at them. If it deletes a test or takes lines out of one, the pull request says so, and that does not depend on an agent telling it. It knows them by where they are (`tests/`, `__tests__/`, `integration-tests/`, `cypress/`, `e2e/` and the steps of `features/`) or by their name (`test_x`, `x_test`, `x.test`, `x.spec`, `x.cy`, `XTest`, `XSpec`, `x.feature`, `conftest.py`). It does not see others, nor one that is still there and is skipped.
- **The settings of a check can turn it off.** `pytest.ini`, `conftest.py` or `pyproject.toml` can say which tests are not run, and `package-lock.json` or `uv.lock`, which program runs them. Phases change them for good reasons, so it is not a question: the pull request says which ones have changed. Look at them.
- **What an agent reads reaches Anthropic:** your project, `/usr` and what the settings show.
- **The room where Claude Code thinks shares your computer's network, including `localhost`.** Only Claude Code runs there, with no tools of its own and without your project; your project's code runs in a separate sandbox without network.

[The rest is here](docs/ARCHITECTURE.md#what-the-sandbox-does-not-stop).

## Good to know

- **One agent at a time** in the whole computer, and one open plan in each project. If another one is working, the command says so and does nothing.
- **How much it spends:** two sessions of Claude Code for each phase if everything goes well, and two more for each `factory fix`. At most 12 a day for each plan. When your quota ends, it waits until it comes back. If you have paid extra use turned on, it stops before, at 95 % of the quota.
- **The settings** of each project are in `~/.config/project-factory/projects/<name>.toml`. `factory project` creates it, and you can change:
  - `[build]` and `[review]`: the model that builds (Sonnet 5.6) and the one that reviews (Opus 5.6).
  - `language`: the one in which the agents write for you. It comes as `"español"`, and it can be `"English"`. The headings of the pull request stay in Spanish for now.
  - `see`: programs outside `/usr`, as `<place on your computer>:<place inside>`. One program: `"~/.local/bin/my-program:/opt/mine/bin/my-program"`. A whole folder, which has its programs in `bin`: `"~/.rustup/toolchains/<name>:/opt/rust"`. With mise, asdf or Volta, show the folder of the version, such as `"~/.asdf/installs/nodejs/<version>:/opt/node"`: their launchers do not work inside.
  - `caches`: folders of your home with libraries already downloaded, such as `[".cache/uv", ".npm", ".m2/repository", ".cargo/registry"]`. Show only the folder of the libraries: the one of the whole program can have keys.
- **Your verify command** has 20 minutes, and there have to be 5 GB free on the disk.
- **What you write in the text of the pull request** stays, if it is before the first mark `<!-- project-factory … -->` or after the last one.
- **After you restart the computer**, it goes on when you sign in.
- **In Ubuntu 24.04**, AppArmor may not let the sandbox open: then `factory project` stops, with what `bwrap` has said.
- **Unexpected errors of the timer** are logged in full in `journalctl --user -u project-factory`. The ones of a command that you run come out in your terminal.
- Git submodules are not copied.

## Uninstall

```sh
factory stop                          # in each project with an open plan
uv tool uninstall project-factory
rm -r ~/.config/project-factory ~/.local/share/project-factory ~/.local/state/project-factory
```

The branches `factory/*` and the references `refs/project-factory/*` stay in each project. The timer goes away when no plan is open. If it is still there, remove it by hand:

```sh
systemctl --user disable --now project-factory.timer
rm ~/.config/systemd/user/project-factory.*
```

## More

- [How it works inside](docs/ARCHITECTURE.md), [why it is like this](docs/ARCHITECTURE.md#discarded) and [what has changed](docs/CHANGELOG.md).
- [How to propose a change](CONTRIBUTING.md), and [how to report a security problem](SECURITY.md).

## Credits

- The harness of this repository, in `.agents/`, is project-harness. Several of its skills are adapted from the [agent harness of Codely](https://github.com/CodelyTV/agent-harness), with the MIT licence: [which ones, and its notice](.agents/templates/THIRD_PARTY_NOTICES.md).
- [bubblewrap](https://github.com/containers/bubblewrap), [gitleaks](https://github.com/gitleaks/gitleaks) and [OpenSpec](https://github.com/Fission-AI/OpenSpec) are separate programs that this one uses.

## Licence

[MIT](LICENSE)
