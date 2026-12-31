# Architecture of project-factory

**What it is:** one command, `factory`, for Linux. Python without dependencies.

**What it solves:** in most of the pull requests of a series, the person only has to say "it is merged, go on". This program says it for them, and watches the agent so that nobody has to.

What was decided against, and why, is in [Discarded](#discarded).

## Parts

| Part | What it has | Files | What it can use |
|---|---|---|---|
| `core` | Which step comes next, what counts as an attempt, the shape and the limits of what an agent leaves | `core/` | Nothing: it opens no files and starts no programs |
| `harness` | The formats of project-harness: plan, specs, verify command | `harness/` | `core` |
| `repo` | The project of the person, with Git, GitHub and gitleaks | `repo/` | `core` |
| `sandbox` | What an agent sees, its limits, and what is done in its copy | `sandbox/` | `core` |
| `agents` | Claude Code: how it starts and how it says that it ends | `agents/` | `core` |
| `store` | Settings, state and the lock, in the folders of the person | `store/` | `core` |
| `desktop` | The timer of systemd and the notices | `desktop/` | `core` |
| `flow` | The steps, in order | `flow/`, `prompts/` | All of the above |
| `cli` | The command and its texts | `cli.py` | `flow` |

## One phase

1. `flow/phase.py` clones the commit of the main branch into a loose copy. A worktree would share the `.git` folder of the person.
2. Two sandboxes open. In one, Claude Code thinks: it has network, and no project and no tools of its own. In the other are its hands (`sandbox/hands.py`): they have the copy, and no network. A socket joins them.
3. The work leaves as one commit in a Git bundle, made inside the sandbox. Outside, Git never runs in a folder where an agent has been: its settings could be a trap.
4. Outside it is compared with what was approved: the fingerprint of the plan, and what decides whether the work is right (`measures` in `harness/files.py`). That is the verify command, the files that it names with their neighbours, the ones that its tools look for, and the ones that Python would take instead of its library. A change there is a question.
5. The verify command of the main branch runs in a new clean copy, also in a sandbox.
6. If everything is right, it stays in the branch `factory/<change>-<phase>`. Until then it is in `refs/project-factory/<change>-<phase>`, where `git branch` does not show it.
7. A new session reviews it in another copy, which is then thrown away. Its answer is its last message, and never a file: the code that it reviews can write in any file of that sandbox. It only sends it back for what blocks; the rest goes in the pull request.
8. Before pushing: the remote has to be private (without one, it is said before the first agent works, and the work stays in the project), gitleaks finds no keys, and a person has accepted the files that run by themselves, also the hooks that Git uses in that project, wherever they are. The push is made from the project of the person, with their account and their hooks.
9. Every 3 minutes a timer starts `factory run`, which looks at how the checks of GitHub are and at whether the pull request was merged, and starts the next phase from the main branch of that moment. The last phase archives the change, and then the timer is removed.

In the pull request, the text of the factory is between two marks: a change only replaces that, and what a person writes around it stays. What it says is [further down](#what-a-pull-request-says). An agent that goes on with a phase gets what was said of it until then, and its own result takes its place, so that nothing old stays there. The message of the commit is the one of the first agent, because the last one only speaks of what it has corrected. The options of a question are kept by their key, and `TEXTS` in `core/state.py` says each one.

`factory stop` leaves a mark next to the state, which belongs to whoever is working, and ends that process as Ctrl+C does.

Each step is saved before the next one starts, and can be done twice without doing anything twice.

## What a pull request says

It has the sections of the guide of Codely for pull requests: why, what changes, before and after, how it was checked, complexity, rollback and authorship. `flow/body.py` writes it.

- **What is always seen is short because it is measured.** `LIMITS` in `core/result.py` says how many texts there are and how many letters each one has, and `ALL` how many in all. The agent measures its own result before it ends, in its sandbox and with that same file, which the prompt tells it to run.
- **What is still too long is cut, and does not come back.** The work is done, and another agent would cost much more than a text. It is whole in the fold. If each text fits and all of them do not, the last rows of the table give way. A diagram is there whole, or goes to the fold. When rows or a diagram are missing, it is said in the place where they would be.
- **A result with a wrong shape does come back**: another agent, and one of the two attempts. That one gets what the last one wrote, so that it only has to correct it.
- **The answer of the reviewer is never refused for its length**, because it is a message and nobody can measure it before it ends. Nor because a finding does not say whether it is serious: then it is.
- **A requirement that the reviewer says is not met is always seen, first and with its name**, however many there are.
- **The tests that were deleted, or that lost or changed a line, are said by the program**, which compares the phase with where it started. No agent has to tell it. `TESTS` in `harness/files.py` says which files are tests, by their name or their folder: one that follows no usual name is not seen. A test that was moved counts as deleted, and one that now is skipped is not seen: that is for the reviewer. It also says which files can turn a check off or change its program, such as `pytest.ini`, `pyproject.toml` or `package-lock.json` (`RULES`): a phase changes them for good reasons, so it is not a question.
- **Nothing is left out in silence.** The rest is in one fold: how to try it, the decisions, everything that is left and the notes. What was cut above is whole there. GitHub takes 65,536 letters, and `_share` is the only place that says how much each part can take: the short ones go whole, and the long ones share what is left and say how many rows they have left out.
- **What is already written for GitHub is never cut.** Half of a piece of code would be alive, and an image in it could send away what an agent has read, only with opening the pull request. Whole rows are left out and, if not even one fits, its text is cut before it is written.
- **What the person asked for or decided is always seen**, and so is what the reviewer marks as serious. Of each, three: the last things that the person said, and the first ones of the reviewer. If there are more, or one is cut, all of them are whole in the fold.
- **An agent writes text, and only text.** The one format that it has is code between backticks. What is in it stays as it was, but for a `<`, so that an order can be copied: GitHub reads nothing there. Out of it, a «@» and a «$» become the wide ones that look the same, because GitHub reads them also after a `\`. The block with the commands has marks that are longer than any inside it. The agent does not write the diagram: it gives steps and arrows, and the factory draws them, because Mermaid also takes links, clicks and settings.
- **There are no screenshots.** The agents have no browser and no network. If something changes on a screen, the table says it in words, and the agent has to say that nobody has seen it. The person looks at it with the commands of the fold, and can add their own screenshots outside of the two marks, where they stay.

## Rules

- Each part uses only what the table says. `Enforced by: tests/test_layers.py`
- What stops an agent has a trap that tries to get past it, and that works when the door is not there. `Enforced by: tests/test_sandbox.py`
- The folder and the branches of the person are never touched. `Enforced by: tests/test_start.py`
- Git reads what an agent has left without the global settings of the person. The hooks that the person has in their project do run, as with any other Git order. `Not checked: a call that forgets it would look the same`
- Nothing merges. `Enforced by: tests/test_pull_request.py`, and the `gh` of `tests/example.py`, which refuses and writes down any order that it does not know
- What is always seen of a pull request is short, and nothing that an agent writes there does anything. `Enforced by: tests/test_body.py`
- At most 3,100 lines in `src/`. `Enforced by: tests/test_layers.py`

## What the sandbox does not stop

- The tests of the project are part of what a phase changes, so an agent could write some that always pass. The factory sees changes in the command, in its files and in what would take their place; the rest, also what those files start in turn and the settings of each check, is for the reviewer.
- The code of a phase runs next to the hands of its reviewer, so it can change what the reviewer reads after running it. It cannot change what the reviewer answers, nor look into the memory of its hands.
- gitleaks does not look inside what is compressed, and does not see a key that is where it cuts a line of more than some 125,000 letters.
- When the branch is pushed, the workflows that the project already had run on GitHub with the code of the phase, with network and with their secrets, before anybody looks at it. A change in a workflow is a question; a change in what it starts is not.
- The agent sees `/usr` and the caches that the settings name. A private library that is there can be read, and what the agent reads reaches its provider.
- The room where it thinks shares the network of the computer, also its local services. Only Claude Code runs there, and never code of the project.
- A hole in the kernel of Linux. For that, a virtual machine would be needed.

## Discarded

- **Planning inside the factory.** The decisions of a plan are where the person has to be: they plan as before, with their agent.
- **A program that is always on**, because it would be one more thing to look after. A timer of the person starts it, and it goes away when no plan is open. It is a file, because a transient timer is lost when the computer restarts.
- **Labels or comments of GitHub as state.** The factory has to know where it is without network: GitHub only says facts, such as merged or closed.
- **Settings inside the project**, because an agent could ask for a wider sandbox.
- **A single sandbox.** The code of the project would run next to the account of the person: the agent thinks in one with network, and its hands work in another one without it.
- **Pushing from the copy of the agent**, because its hooks could be a trap; **with force**, because what a person has added would be lost; and **the branches of the person**, because the factory never touches them.
- **Phases in parallel**, because they would clash.
- **An answer of the reviewer in free text.** It has an exact shape, and one that does not fit counts as a failure.
- **Asking before any change near the verify command.** A question for each phase teaches to say yes: what a phase changes every day is said in the pull request, or is for the reviewer.
- **The history as gitleaks reads it.** It passes over some names, over what Git does not take for text, and over the messages: it gets each changed file and each text for GitHub instead, with a name of ours.
- **Asking the agent to be short, and nothing more.** The texts came out too long: the program measures them.
- **Mermaid written by the agent**, because it can carry links, clicks and settings.
- **Screenshots.** A browser or a network for the agents would open the sandbox.

## Next steps

Out of the first version: ideas and small tasks, plans written by the factory, the comments and the failed checks of GitHub, other agents (they do not say how to take their own tools away), a screen, pull requests in other languages, and repairing a plan halfway: if it is wrong, it stops and asks.
