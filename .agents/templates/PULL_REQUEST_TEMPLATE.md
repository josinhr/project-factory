<!-- 300 words at most, without the diagrams. The rest goes in the folded block at the end. -->

## 🎯 Why

<!-- The problem or goal in 1–3 plain sentences. Link the issue or the discussion. -->

## 🛠️ What changes

<!-- 2–5 bullets with what a reviewer must know. Not the commit list. Mark what breaks something. -->

-

## 📸 Evidence

<!--
Show the change that "Why" describes, not a side effect of it. For a fix, the "before" with the failure matters most.
Start with one line that tells where each side comes from (commit, branch, URL, shared input). The main change goes first. Other blocks: a ### heading and one sentence on what to look at.
- Visual change: screenshots of desktop (1440 px) and mobile (390 px), before and after, with the same viewport and crop.
- Flow: a short video or GIF, and one sentence with its steps and duration.
- Behavior without a visual change (commands, APIs, scripts): the same input before and after, and the output of each side in code blocks.
- Architecture change: a Before and an After Mermaid diagram, one above the other (flowchart TD for decisions, sequenceDiagram for the order of calls, flowchart LR for dependencies). Green is added, red dashed is removed, amber is changed.
Delete this section if nobody can observe the change outside the tests and the architecture does not change.
-->

|             | Before | After |
| ----------- | ------ | ----- |
| **Desktop** |        |       |
| **Mobile**  |        |       |

## ✅ How I verified it

<!-- Commands that you ran and their result, manual checks and, in one line each, what you did NOT check, what can still fail and what you left out, with the reason. -->

-
- **Not checked or left out:**

## 🧩 Complexity

<!-- How hard the change is to review, and what makes it so: "medium · a new endpoint, use case and table". -->

**Level:** low / medium / high ·

## 🚀 Deploy steps

<!--
Only if someone must do something by hand to ship this pull request. Delete this section otherwise.
One numbered checkbox per step, in order. Each step says when to run it, where, and the exact command, query or flag.
Whoever runs a step checks its box. Merge only when every "Before merging" box is checked.
-->

1. [ ] **Before merging:**
2. [ ] **After deploying:**

## ↩️ Rollback

<!--
How to undo this pull request in production, as steps in order.
- Code only: "Revert this pull request."
- Feature flag: name the flag and the value that turns the change off.
- Database migration, backfill, queue, cron or external config: write each step with the exact command or migration name, and say what data is lost or kept.
- If it cannot be undone (data deleted, emails sent), say so and write what to do instead.
-->

-

## 🤖 Authorship

<!-- One sentence: the tool and the model that wrote it, then who started the work. Never write "the user". -->

<details>
<summary>More detail</summary>

<!-- How to try it, other cases, whole outputs. Or delete it. -->

</details>
