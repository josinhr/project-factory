# One GitHub issue for each phase

An option of [`rpi-plan`](../SKILL.md), for a team that follows its work in GitHub issues. The plan stays in `openspec/changes/<name>/plan.md`: the issues show who does what and what is finished, and they do not repeat its tasks.

> [!CRITICAL]
> Do NOT create or edit any GitHub issue until the user has agreed on the specific public contracts to be considered and the implementation phases, and has asked for the issues. If the repository is public, the issues are public too: say it.

## Issue structure

A plan is a **tree of issues**, using GitHub's **native sub-issues** feature:

- **Parent "plan" issue**: the one that describes the task. If there is none, propose to create it with the `Goal` of the plan. The parent depends on its children: when every child issue is closed, the parent closes too.
- **One child issue per phase**: it holds the phase description, where the plan is, and a reference back to the parent (`Part of #<parent>`). Every child is attached to the parent as a **native GitHub sub-issue** (via the sub-issues API), not only as a checklist link.

```
#12 Product Bundles (parent plan)
     - [ ] #13 Phase 1: ...
     - [ ] #14 Phase 2: ...
#13 Phase 1: ...   (child)
#14 Phase 2: ...   (child)
```

## Steps

Never hardcode a repository: let `gh` resolve it from the local Git remote. Confirm the repository `gh` resolves with `gh repo view --json nameWithOwner --jq .nameWithOwner`, and check that the issue of the task belongs to it. If it does not, stop and ask the user to run the skill from the clone of that repository.

1. **Put the plan on GitHub first**, because the issues point to it. Say what you will push and where, and wait for a yes. Then commit it in the branch of the first phase, `<name>-1`, and push that branch, or the main branch if the project works there.

2. **Create one child issue per phase** with `gh issue create`, with the title `Phase <n>: <title>`. Each child issue body must contain:
   - The phase description.
   - Where its tasks and its contracts are: "Phase <n> of `openspec/changes/<name>/plan.md`", and "in the branch `<name>-1` until phase 1 is merged".
   - A `Part of #<parent>` reference line.

3. **Attach every child as a native sub-issue of the parent**, in order. The API expects the child's numeric database `id` (not its issue number), so resolve it first. The `{owner}` and `{repo}` placeholders are substituted by `gh` with the current repository:

   ```bash
   child_id=$(gh api repos/{owner}/{repo}/issues/<child> --jq .id)
   gh api --method POST repos/{owner}/{repo}/issues/<parent>/sub_issues -F sub_issue_id="$child_id"
   ```

4. **Update the parent issue** with `gh issue edit <parent> --body-file <file>` so its body contains a `Phases` checklist that links every child issue (`- [ ] #<child> Phase <n>: <title>`). Preserve the original task description from the parent issue: keep it as-is and append the new content below it, separated by a `---` line (do not lose or rewrite the original text).

5. **Write the numbers in the plan**: `Issue: #<parent>` in Goal, and `Issue: #<child>` under the title of each phase, and push that change too. `/rpi-implement` and `/create-pull-request` read them there.

## Parent / children relationship

- Each phase pull request closes its own child issue on merge.
- The parent plan issue tracks its children through its `Phases` checklist; GitHub checks each item as the corresponding child issue closes.
- The last phase pull request also closes the parent, so completing the final phase closes the whole plan.
