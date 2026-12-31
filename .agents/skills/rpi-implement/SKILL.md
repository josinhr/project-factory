---
name: rpi-implement
description: Implement one phase of the plan specified by the user. Only implements a single phase per invocation, then stops for user review. Never commits automatically, and never merges a pull request.
argument-hint: "[change | URL of the issue of a phase]"
disable-model-invocation: true
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
  credits: THIRD_PARTY_NOTICES.md
---

# Implement a plan phase

> [!CRITICAL]
> Implement **ONLY ONE phase** per invocation. After completing the current phase, **STOP** and wait for the user to review the changes. Never proceed to the next phase without explicit user approval.

> [!CRITICAL]
> **Never commit or push changes automatically.** Only suggest commit messages. The user decides when to commit.

> [!CRITICAL]
> **Never merge the pull request.** The user decides when to merge.

## Determining the current phase

The **current phase** is the first phase in `openspec/changes/<name>/plan.md` that has at least one unchecked (`- [ ]`) to-do item. If the user gives the issue of a phase, it is the phase with that number; if they give the issue of the task, it is the current phase of its plan. If all phases are fully checked, inform the user that all phases are complete and do not re-implement.

## Steps to implement a plan phase

1. **Ask the user for the plan** to implement if not already specified and there is more than one. If its `approved_at` is empty, show it and ask for approval first.
2. **Identify the current phase** using the rule above.
3. **Create a branch for the phase** from the updated main branch, with the name `<change>-<phase number>`. If `<change>-1` already exists with the plan committed, phase 1 goes on in it: the plan is not in the main branch yet. If the phase has an issue of this repository and its branch does not exist, link it: `gh issue develop <phase-issue-number> --name <change>-<phase number> --checkout`. It creates an empty branch in GitHub: say it first. If the pull request of the previous phase is not merged yet, say so and let the user choose: wait for it, or start from its branch (`--base <branch>`, also in the pull request). In that case they are merged in order: GitHub only closes the issue when the pull request goes into the main branch. Skip this step if `AGENTS.md` says that the project works in the main branch.
4. **Implement** the to-do actions of the current phase only, tests first: see each one fail before you write the code that makes it pass. Do NOT implement any other phase. If the plan is wrong or not enough, say so and wait: do not widen the scope on your own.
5. **Verify the changes** (typechecking, linting and tests) with the [`rpi-verify`](../rpi-verify/SKILL.md) skill, and fix any issue before continuing.
6. **Update the plan file** according to the considerations below specified.
7. **STOP.** Tell the user to review the changes: what they can see or try now, how, and what is left out or in doubt. **Suggest 3 alternative commit messages** (they are also the pull request titles). Follow the commit message convention defined in the [`commit-messages.md`](../git-commit/references/commit-messages.md) file. Use different plausible commit message types in the 3 alternatives. In the suggestion, make it simple to reply something like "commit with message 1" or "open the PR with title 1".
8. If this is the implementation of the last phase of the plan, suggest the user to export the conversation (using their tool) and store it as a `.md` file alongside the related plan: `openspec/changes/<name>/conversation.md`. They export it outside the repository. Read all of it there, take out keys, personal data and anything of other people, tell the user what you took out, and copy it next to the plan only after a yes to that file: choosing a commit message is not that yes. If the repository is public, recommend not to save it, because anybody will read it.
9. **When the user picks one:**
   - If this is the last phase of the plan, archive the change first, as `rpi-verify` says, so that it goes in the same commit.
   - Use the [`/git-commit`](../git-commit/SKILL.md) skill to commit the changes specifying the chosen message. The plan goes in the same commit as the code.
   - If they asked for the pull request, push the branch and open it with the [`/create-pull-request`](../create-pull-request/SKILL.md) skill: one pull request for each phase. If the phase has an issue, merging it closes the issue.

## How to update the plan file

### 1. Update the plan file frontmatter

Do not modify the current plan file frontmatter, only add or update the following information to it:

```markdown
---
implemented_by:
  tool: "{ tool }"
  model:
    name: "{ model.name }"
    version: "{ model.version }"
    reasoning_effort: "{ model.reasoning_effort }"

last_implementation_at: "{ current_date }"
has_completed_all_phases: "{ true | false }"
---
```

- `implemented_by`: The tool and the model used to make the change, with the same fields as `created_by`. Empty what you do not know, never a guess.
- `last_implementation_at`: The current date in the format ISO 8601 RFC 3339 (`YYYY-MM-DDTHH:MM:SSZ`).
- `has_completed_all_phases`: Whether this has been the last implementation of the plan and all phases have been completed or not.

### 2. Update the plan file content

- Check the checkboxes of the current phase to-do list that have been completed. Check also the last one, STOP, because you stop right after this: a phase with something unchecked is still the current one.
- Add to Decisions what was decided on the way.
- Update the plan next step section with the next phase to be completed.

## General considerations

### Logical reasoning

- Use AGENTS.md file as a reference while:
  - Proposing application services, domain events, tests, etc.
  - Following code conventions and architecture decisions (all inside the docs/ directory).
  - Determining the test suites and tests cases to be created/modified/deleted.
- Use the available agent tool such as `AskUserQuestion` or `functions.request_user_input_async` to offer several alternatives for the user to choose from and ask questions.

If the project has its own OpenSpec with another schema, its file of tasks is the plan. A plan of an earlier version, in `.agents/plans/`, is finished there in the same way.
