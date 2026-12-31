---
name: rpi-verify
description: Run deterministic verification (tests, lint, typecheck, build) before closing a phase or an OpenSpec change, and archive the change when it is finished.
disable-model-invocation: false
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
---

# RPI Verify (`rpi-verify`)

`OPENSPEC` below means `sh openspec/schemas/rpi/openspec.sh`, or the OpenSpec command of the project if it does not have that file.

Run before marking a phase or a change complete. Never claim work is done without fresh command output, or the one of this same commit, as step 1 says.

## 1. Deterministic Checks
1. **Automated suite:** Run the command after `Verify command` in `AGENTS.md`; require exit code `0`. If it already passed on this same commit and the tree is clean, that result is enough: do not run it again. If no file names it, run the test suite, linter, typecheck and build, then ask the user which single command should do all of that and write it there: ``- **Verify command:** `<command>` ``.
2. **Diff hygiene:** Inspect `git status` and `git diff --stat` to confirm no unintended files, debug leftovers, or secrets are included.
3. **Specs:** compare the diff with the specs of the change, with `spec-review`. Before closing the change, always; after each phase, for its scenarios.

## 2. Close the change
When every task is ticked and the user has reviewed the last phase, and in the same branch and commit as that phase, run `OPENSPEC archive <change> --yes`. It moves the change to `openspec/changes/archive/` and brings its specs into `openspec/specs/`: read that diff, because those specs are from now on what the project promises. Then run the verify command again, and update `ROADMAP.md` / `CHANGELOG.md` if applicable.
