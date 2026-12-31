---
name: security-scan
description: Look for security problems in the code with OpenHack, after saying what it costs and what it sends, and check each finding before telling the user.
argument-hint: "[folder]"
disable-model-invocation: true
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
---

# Look for security problems (`security-scan`)

OpenHack is a separate program that reads the code with several AI agents. It does not run the project. It is worth its cost at three moments: when the harness arrives in a project, before publishing it on the internet, and when the user is worried about something.

Run it always with the script of this skill, which uses one checked version without telemetry: `sh .agents/skills/security-scan/openhack.sh <command>`.

## 1. Prepare it, without scanning
- **Permission.** The first command of the script downloads OpenHack, a program from the internet. Ask before you run it the first time on a machine, with its name and the version that the script says. Without a clear yes, stop here.
- **Folder.** The one with the code that runs, not the whole repository: tests and documents cost the same and rarely matter. If the code is spread out, scan the root with a `.openhackignore`, which is written like `.gitignore`.
- **Private things.** OpenHack leaves out what Git ignores and the usual files of keys, but not a password inside the code or some data with another name. List what it would read (`git ls-files --cached --others --exclude-standard <folder>`) and look for them. If there is any, stop and tell the user: that comes first.
- **Size.** Count the files and the KB of that list. Expect one review for each 32 KB or 6 files, with several calls each, and three more reviews for each possible problem.
- **Provider.** `openhack.sh providers` says which ones are ready. With `--claude-code` or `--codex` it uses the subscription that is already signed in.

## 2. Ask
Tell the user, in a few lines: the folder and its size, that pieces of that code go to the AI provider, and that it uses the limits of their subscription. The spending limit of OpenHack does not work with a subscription, so say also how you will stop it. **Wait for a clear yes.** If the code belongs to a company or a client, ask whether they allow it.

## 3. Scan
```bash
sh .agents/skills/security-scan/openhack.sh scan <folder> --claude-code --model <model> --workers 2 --steps 8
```
- Name the model: without it, OpenHack uses its own default, which can be an old one.
- Run it in the background and look at it from time to time. To stop it, send it an interrupt (Ctrl+C): it keeps what is done, and `resume <scan-id>` goes on if the code has not changed.
- **Partial** means that a part has not been reviewed. Say which, and never call it clean.

## 4. Check each finding
They are opinions of an AI, not proof. For each one, open the code and answer: can somebody from outside get there?, is there something before that stops it?, what would they get? Then record it with `status <scan-id>:<finding-id> dismissed`, or leave it open. Do not run its proof of concept against anything without asking.

## 5. Tell the user, and only the user
In the conversation, the worst first: what could happen, where (`file:line`), whether you have confirmed it, and the fix that you propose. Then the ones you discarded, with the reason, and what was not reviewed.

- **Findings never go in the repository**, a commit, an issue or a pull request: a public description of an open hole helps who wants to use it. OpenHack keeps them in `~/.openhack`, out of the project.
- Fix only what the user chooses, with a test that fails first. If the project is public, ask how to describe that commit.
- If the same mistake can come back, propose `create-rule`.
