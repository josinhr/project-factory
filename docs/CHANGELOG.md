# Changelog

What a person who uses it will notice. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

The first version, 0.1.0.

### Added

- `factory project` prepares a project and runs its checks in the sandbox, without an agent.
- `factory start` takes an approved plan of project-harness 4.0 from phase to phase: an agent builds, the checks run in a clean copy and another agent reviews.
- Each phase arrives as a pull request on a private remote, after looking for keys. Merging it starts the next one.
- The text of a pull request is short: why, what changes, a table with before and after, a diagram if a flow changes, what is left to fix and how to go back. The rest is folded, with the commands to try it ready to copy.
- The program itself says in the pull request which tests a phase has deleted or cut, and which files that can turn a check off it has changed. It names each requirement that is not met.
- `factory status` and a notice say if GitHub has the pull request in red, and then nobody is told to merge it. Another notice says when it is right again.
- One model builds and another one reviews: Claude Sonnet 5.6 and Claude Opus 5.6, unless the settings say something else.
- `factory fix`, `factory answer`, `factory stop` and `factory status`, which says in which folder the orders of each plan are given.
