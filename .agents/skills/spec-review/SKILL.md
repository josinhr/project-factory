---
name: spec-review
description: Compare a diff with the OpenSpec specs of its change, requirement by requirement, and say what is missing, different or not asked for. It does not judge the quality of the code. Use before you close a change, or when the user asks if the code does what was agreed.
disable-model-invocation: false
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
---

# Does the code do what was agreed? (`spec-review`)

Only that question. For bugs, security and style, use the review of your tool (`/code-review` in Claude Code). If you can, do this with a clean context: whoever wrote the code tends to see what they meant.

1. **Choose the two sides.** The diff since the base branch, and the change in `openspec/changes/<name>/` (or in `archive/`, if it is already closed). If there is no change, compare with the specs in `openspec/specs/` that the diff touches. If there is nothing written, say so and stop: there is nothing to compare with.
2. **Go through each requirement and each scenario.** Look for the code that does it and the test that proves it. Reading the plan or its ticked tasks is not proof.
3. **Go through the diff the other way.** What does it do that no requirement asks for? Does it break a requirement of another spec? Do the public contracts match the plan?
4. **Report**, with the most serious first:

| Requirement or scenario | Result | Where |
|---|---|---|
| Name | Done / Without a test / Different / Missing | `file:line` of the code and of the test |

After the table: what was done and nobody asked for, and one line at the end, **It matches** or **It does not match**, with what has to change. When code and spec differ, do not choose which one is right: ask the user.
