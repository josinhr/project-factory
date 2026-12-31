---
name: deterministify
description: Turn the conventions of a repository into deterministic rules (linter config, custom lint rules, tests) that fail in seconds. Written conventions first, patterns that only the code shows second.
argument-hint: "[docs | conventions] [path …]"
disable-model-invocation: true
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
  credits: THIRD_PARTY_NOTICES.md
---

# Deterministify

A convention holds only if an agent loads it, reads it the way the team does, and a reviewer catches the miss. Where the code does one job in two ways, an agent copies whichever it reads first. This skill turns each convention that code can check into a **rule** that fails in seconds, so the agent corrects itself.

## Arguments

`/deterministify [docs | conventions] [path …]`

Both are optional. The first word is a mode only when it is exactly `docs`, `conventions` or `patterns`. The last two are the same mode, `patterns`. Anything else is a path: write `./docs` for a folder of that name.

| Mode       | Conventions it enforces                          | It asks before enforcing                  |
| ---------- | ------------------------------------------------ | ----------------------------------------- |
| (none)     | Written first, then the ones only the code shows | Once, and only where the evidence is weak |
| `docs`     | Written: docs, `AGENTS.md`, ADRs, comments       | Nothing, except the two cases of step 4   |
| `patterns` | Mined: jobs the code does in more than one way   | Which way is current, where in doubt      |

`conventions` is an alias of `patterns`: wherever this skill says mode `patterns`, it means either of them.

A path narrows the run, and alone it chooses the mode by what it holds:

- **Documents** (a file, several, a folder of them): mode `docs` over those documents only. This is how to enforce one convention, or one set.
- **An area of code**: no mode. The written conventions whose scope reaches the area, then the patterns mined inside it.

Without a path, process the whole repository.

## Principles

- **Written first.** A written convention is a decision the team already made: enforce it without asking. A mined one is evidence: the user confirms it where the evidence leaves doubt. Written outranks mined.
- **Exact or skip.** Enforce a convention when a rule covers all of it and reports only real violations. The effort to write the rule is no reason to skip. A rule that has to guess (which class is an aggregate, which file is an entrypoint) is.
- **Baseline.** The rule is an error for new code. The code that already broke it the day it arrived is its **baseline**: the rule ignores it, and the baseline only shrinks. Leave that code as it is.
- **Red, then green.** A rule counts once you have seen it fail on a violation and seen the repository pass.
- **Two stops.** One question before enforcing, with only what the repository cannot answer. One offer at the end. And one message at the start, only with what the user has not said: whether you may commit, and whether you may download a linter to try it.
- **Nothing left out in silence.** What you skip, and what the user declines, goes in the report of step 8 with its reason. A document is not enough: the user may never open it.

## Steps

### 1. Survey the tooling

Read the lint, format, test, hook and CI configuration. Done when you can state:

- the one command a contributor runs to check their code (`Verify command` in `AGENTS.md`), and the CI jobs that run the linters and the tests
- each language with code of its own that has no linter in that command, and each installed linter with rules for probable mistakes that nobody turned on. [`references/linters.md`](references/linters.md) says what to propose in step 4, which rules to turn on in step 5 and how to run them
- each deterministic tool that command runs, the languages it parses, and the file where each takes a new rule
- how one rule behaves when two blocks of configuration match the same file: do its options merge, or does the last block replace the others?
- how the repository exempts existing code from a rule today
- where tests of rules live and which command runs them, if any
- the hook that lints the changed files before a commit, if any
- what passes here and fails in another place. At the end, run the check command in a clean clone if there are commits, and say in the report that GitHub has not run it yet:
  - paths that leave the repository (`../`): a worktree, a clone and GitHub do not have them. And the folder of the user can have older libraries than the ones the command needs
  - tests that need a program, a device or a permission of this machine. If the command skips them, it says how many and why
  - in the quick command, tests that measure seconds, and `git diff --cached`, which misses what `git commit -a` adds: compare with `HEAD`
  - the hook is one for all the worktrees: an older branch may not have its command
- whether you may commit. If the user has not said it, ask it now, in one line: one commit for each convention, in a branch of your own, and nothing pushed. Afterwards they are hard to separate, because several rules share a file
- whether you may download and run each linter you are going to propose, if the machine does not have it. Ask it in that same message, as `references/linters.md` says

### 2. Collect the conventions

- Written: follow [`references/docs.md`](references/docs.md). Skip it in mode `patterns`.
- Mined: follow [`references/patterns.md`](references/patterns.md). Skip it in mode `docs`.

With both, the written pass is evidence for the mined one: a job is out of scope when a rule already enforces it or a convertible statement decides it, whatever the recent code does. A job that a held pair of statements decides gets no card of its own: the card of the pair settles it. And a statement that names the current way of a job is intent for that job, even if the written pass skipped it.

Done when the completion criterion of each file you followed holds. With nothing to enforce and no linter to propose, say so in one line, name the jobs with no clear winner and the conventions that stay as advice, with the reason in a few words, and end.

### 3. Choose the mechanism

Give each convention that no working rule enforces yet the first **rung** that covers it. Check that the installed version of the tool has the rule before you choose it. Install nothing yet. Search the tests for the words of the convention too: one of them may already check it. A convention whose rule exists but is broken keeps that rule as its mechanism: repair it, and add no second rule.

1. The type system or the formatter.
2. A built-in rule of an installed linter.
3. A generic configurable rule of an installed linter, such as restricted imports or restricted syntax.
4. A plugin that the community maintains for an installed linter.
5. A custom rule in the local plugin of an installed linter.
6. Out of reach of every installed linter (a language with none, files that are not code, a check that crosses files): follow [`references/new-tool.md`](references/new-tool.md).

Each convention gets its own rule, with its own message and its own baseline. If a generic rule is already set for the same files, by the repository or by another convention of this run, and its options replace instead of merge (step 1), go one rung down.

Done when every convention has a rung, a dependency to propose, or a skip.

### 4. Ask once

Three things need the user: a dependency to install (a linter for a language that has none is one), two convertible statements that contradict each other, and a mined job whose evidence leaves doubt (`references/patterns.md` says which). Each one becomes a **card**. Conventions that hang on no card do not wait, and the user does not vote on them: take them through steps 5 to 7 first.

Then send the one message of [`references/ask.md`](references/ask.md). With no card, send no question: say what you enforced and continue.

Done when the user has answered, or at once when you sent no question. Take what they accepted, and only that, through steps 5 to 7. A card where they chose an alternative goes through step 3 first, with the tools already installed or approved. From here to step 8, ask nothing more:

- A card they decline: skip its convention.
- A dependency they decline: install nothing, and take each convention that needed it one rung down to a tool already installed, or skip it.
- A linter they decline: write the line `**No linter:**` of `references/linters.md`.

### 5. Write the rule

Write the good changes of step 6 first. For each convention that has not gone through this step yet:

1. Add the rule as an error for the whole scope of the convention. When the argument is an area of code, the rule covers only the part of that scope inside the area, and so does its baseline. If a rule already enforces part of this same convention, extend it. Never add the convention to a rule that serves another one: step 3 gave it its own. Encode the exceptions a document allows in the rule or its scope, with a comment that names the document.
2. Write its message for the agent that will read it: what to do instead (`What to do: <the correction>`), and where the convention lives (`Convention: <path of the document>`, or the path of the canonical example). If the rule takes no custom message, put that line as a comment next to the rule.
3. Run the rule on the repository. What fails is the baseline. Count with this run, never with a text search: the rule finds cases a search misses.
4. Record the baseline by the smallest unit the tool can name: a file, or an object inside it (a table, a symbol) when one file holds many. Use the first mechanism available: the native suppressions file of the tool, then a list of exempt units in the configuration of the rule, then inline comments. A rule that is a test keeps its list in `.harness-baseline.json`: `{"<rule>": ["<path>"]}`. If a unit has several violations, write each one, also if two are the same: `["<path>: <message>", "<path>: <message>"]`. With only how many there are, a new one could take the place of an old one. JSON has no comments: say in the test that the list only shrinks. Escape each path where the tool reads it as a pattern. State next to it that it only shrinks, and make that true: whatever the mechanism, a check fails when a unit of the baseline no longer breaks the rule. Its message says which line to delete.
5. Do not fix the violations, not even with a safe autofix: a run over a whole project would change what its users see together with its rules. They are the baseline, and step 8 lists them. If the user asks to fix some, each group goes in a commit of its own, after the rule.

### 6. Prove it

For each rule, built-in or custom, under the real configuration of the repository:

- **Red**: it fails on a violation that is outside the baseline. Take the violation from real code, or write the smallest one.
- **Green**: it passes on code that follows the convention, and on three good changes that you write before the rule: one more item of a kind that the project keeps adding, made the way its documents say, and two with new code in the style of today. If one fails, check first that the change is right, and then make the rule narrower.

Keep both cases as **rule tests** while the whole suite of them runs in seconds: a tool upgrade can break a rule, and a broken rule looks the same as a rule that everybody follows. Write each case as a fixed sample inside the test, copied from the code if you need it. A case that reads a file of the project, or changes a copy of it, fails with the next good change to that file. Use the place step 1 found, or create it with the test runner the repository has. Run them in the CI job where the tests of the repository run. Keep the red cases out of the real lint, the formatter and every other check. With no test runner, or a suite that takes longer, prove red with a temporary file and delete it.

The check command of step 1 must run every rule and every new linter, and CI the whole of it. If a hook lints the changed files before a commit, it runs the new rules and tools too.

If you wrote rules of your own (rungs 5 and 6), ask for a second reading by another agent, or a subagent with a clean context. Give it the conventions and the rules, and ask for good changes that fail and bad ones that pass. Without one, say in the report that nobody else has read them.

Done when every rule has gone red and the check command is green on the repository.

### 7. Commit

Commit only with the yes of step 1. With a no, or with nobody to answer, commit nothing and propose the commits in the report.

One commit per convention, with the convention of the repository for commit messages: the rule, its rule tests, its baseline and, for a written statement, the line `Enforced by: <tool> · <rule>` next to it, naming only what the rule checks. When the rule covers less than the scope of the statement, as in a run over one area, the line says where: `Enforced by: <tool> · <rule> (only in <area>)`. If the document is handed out to other people or projects, do not write in it: keep those lines in a table in the docs folder. Shared tooling goes first, in its own commit. Push nothing and open no pull request.

### 8. Report and offer

First close the list of [`references/docs.md`](references/docs.md): read each source again next to it, add what is missing and take it through steps 3 to 7. Go on when no row is without a result.

Answer with one bullet per rule, grouped by mechanism (configuration, custom rules, new dependencies): the convention in a few words, written or mined, the rule, and the size of its baseline, with the code of the app in it that looks like a real bug. Past fifteen rules, group them by area and give counts. Say where you enforced less than the sentence states, name the jobs with no clear winner, and list what was left out: each convention that stays as advice, each language without a linter and each card that the user declined, with the reason in a few words. Say how many lines the checks add and how many the code has. Close with how to migrate a file of a baseline: change the code, remove it from the baseline.

Then send the offer of [`references/document.md`](references/document.md).

## Large runs

With dozens of conventions, build the shared pieces first (the place for rule tests, the baseline mechanism and its check). Then split steps 5 to 7 by area into subagents that own their files: one configuration file per area, one rule file and one baseline per rule. Only the main agent writes in what they share, such as `.harness-baseline.json`.
