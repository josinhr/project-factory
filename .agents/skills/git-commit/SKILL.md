---
name: git-commit
description: Create a git commit following the team's Conventional Commit conventions. Use when the user asks to commit changes or create a commit.
disable-model-invocation: false
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
  credits: THIRD_PARTY_NOTICES.md
---

## Context

If the user does not specify the commit message, gather context about the current Git changes to determine it: `git status`, `git diff HEAD`, the untracked files, the current branch and the recent commits.

## Your task

Create one Git commit for the change, only when the user has asked for it or has approved a way of working that includes it. Follow the conventions in [`references/commit-messages.md`](references/commit-messages.md) to determine the commit message if it has not been already specified.

- **One idea for each commit.** Add files by name. If there are changes that are not yours, leave them out and say so. Only if there are two ideas, make two commits.
- **Read what you are going to save** (`git diff --staged`): no keys, personal data, debug leftovers or unrelated files.
- **If the repository has another convention, follow it:** one that is written, that a hook or a script checks, or that all the last commits share, also for the language. A history without order is not a convention.
- **If you are in the main branch** and the project works with pull requests, create a branch first.
- **If a hook stops it, fix the cause.** Never use `--no-verify` or change the settings of the hooks. If the cause is not yours, tell the user.
- Do not push, unless that was also asked for.

## Co-authors

Always add a co-author trailer to the commit message. If your tool already gives you the exact line, use that one. If not, use the following format, without the part that you do not know: never guess it.

```text
Co-Authored-By: {tool} - {model.name} {model.version} ({model.reasoning_effort}) <{tooling_email}>
```

- `tool`: The AI coding tool used (e.g. `Claude Code`, `Cursor`, `Copilot`, `Codex`)
- `model.name`: The name of the model used to make the change (e.g. `Claude Opus`, `Cursor Composer`, `OpenAI GPT`)
- `model.version`: The version of the model used to make the change (e.g. `4.6`, `1.5`, `5.4`)
- `model.reasoning_effort`: The reasoning effort of the model used to make the change (e.g. `low`, `medium`, `high`)
- `tooling_email`: the address that the tool uses in its own commits. For Claude Code, `noreply@anthropic.com`. For another one, look for it in the commits of this repository or in the documentation of the tool, and do not guess it: with an address of someone else, the commit would name them
