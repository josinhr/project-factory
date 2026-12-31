# Agent Guidelines

Write your project's own rules here, outside the marked block. They win over the block and over the skills.

- **Verify command:** `python3 scripts/verify.py`
- **Languages:** code, names, specs, plans and prompts for agents, in English. The README is in English and Spanish; what a person reads in the terminal and in pull requests is in Spanish for now.
- **Python 3.11 or later, without dependencies.** Linux only: it uses systemd and bubblewrap.
- **It names nobody:** no names, projects or paths of a real person, also in the tests. What belongs to one computer goes in its own settings, outside this repository.
- **Layers:** `cli` uses `flow`, `flow` uses the pieces, and the pieces use only `core`, which opens no files and starts no programs. `tests/test_layers.py` checks it.
- **Each door has its trap:** what stops an agent has a test that tries to get past it.
- **Size:** at most 3,100 lines in `src/` for the first version. Raising it is a change that the user approves.

<!-- project-harness:start -->
## How to work

A person reviews what a change does, and not how it is written: the conventions that code can check are rules that fail by themselves.

1. **Rules first.** Read the conventions of your task before you write. When the user corrects you on a convention of the project, or a mistake happens twice, use `create-rule`: it leaves a check that fails by itself. `deterministify` does it for a whole project. A language without a linter is something to propose, not to pass over, unless a line `**No linter:**` says that the user does not want one.
2. **Do the task**, with a test that fails first. Do not widen the scope on your own.
3. **Verify (`rpi-verify`, and `spec-review` if there are specs).** Run the verify command of the project (exit `0`) and show evidence. Never say that something is done without it.
4. **Commit (`git-commit`)** when the user asks for it.
5. **Open the pull request (`create-pull-request`)** when the user asks for it: with the result before and after, and what was not checked. It is a draft until it is finished. **Only a person merges**, and nobody goes around a hook that fails.

**For larger tasks, plan first.** A task is large if at least one of these is true:

- It needs several phases that are reviewed one by one: a new section with its screens, its logic and its data.
- It changes something that others use: an endpoint, a command, a file format, a shared library.
- It moves or deletes stored data: a migration, a change of table.

Then propose `/rpi-plan` to the user, who is the one that starts it. It writes an OpenSpec change in `openspec/changes/<name>/`: what the project will do (`specs/`) and the plan, in phases (`plan.md`). **Wait for explicit human approval** before you write code, and then do one phase at a time with `/rpi-implement`. The rest goes without a plan: fixing a bug, a text, a new filter in a list, updating a library.

**Say what you left out.** If you skip something that the user or a skill asks for, say it in your final message, with the reason. Writing it in a document is not enough.

The skills are in `.agents/skills/`. Only the user starts `rpi-plan`, `rpi-implement`, `spec-from-code`, `architecture`, `deterministify` and `security-scan`: propose them by name, and wait.

- **What the project does** is written in `openspec/specs/`. If the code and a spec disagree, say so: do not choose on your own. If the user asks for a small change without a plan and it makes a line of a spec false, correct that line in the same change and say it. For what has no spec yet, propose `spec-from-code`.
- **How the code is organised** is in `docs/ARCHITECTURE.md`, if the project has decided it. If not, follow the shape that the code already has, and add no layers on your own. Propose `/architecture` only when the project starts or a new part of it is born.
- **OpenSpec** runs with `sh openspec/schemas/rpi/openspec.sh`. Without arguments, it checks the specs and the plans. If that file is not here, use the OpenSpec command of the project.

### Documentation (`project-doc`)

- **What is left to do, the bugs and the changes** are in `docs/ROADMAP.md` (or `ROADMAP.md`), `docs/BUGS.md` and `docs/CHANGELOG.md`. `project-doc` says how to write each one. If the roadmap points to another place, progress lives there.
- **Conventions** that no check covers are in `docs/`. Keep an index of them in `AGENTS.md`, outside this block, with one line for each that says when to read it, and read only the ones of your task.

### Safety

- Never commit keys, tokens, passwords or personal data.
- Ask before destructive, irreversible or public actions. Before a project is published on the internet, propose `security-scan`: only the user starts it.

### After context compaction

Do not guess conventions or state. Before editing anything:

1. Read `AGENTS.md` again (and `AGENTS.local.md` if it exists), and the active change in `openspec/changes/`.
2. Run `git status` and the project's verify command.
<!-- project-harness:end -->
