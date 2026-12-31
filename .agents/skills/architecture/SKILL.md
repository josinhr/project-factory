---
name: architecture
description: Look at a project, propose the folder structure and the dependencies between its parts that suit its type, wait for approval, and leave checks that keep them.
argument-hint: "[path]"
disable-model-invocation: true
user-invocable: true
metadata:
  pack: project-harness
  version: "4.1"
  license: MIT
---

# A structure for this project (`architecture`)

The best structure is the smallest one that solves something that hurts here. Leaving the files where they are is a valid answer. **Until the user approves, only read.**

## 1. Say what it is
Read `AGENTS.md`, the documents about its design and the list of files (`git ls-files`). Give a type to each part, because a project can have several:

| Type | How to know it | Where to start from |
|---|---|---|
| **Application** | It calculates, decides or keeps the state of something | A core with the decisions, adapters for the outside, and an entry that joins them. If it has several areas that change separately, first a folder for each area |
| **Library** | Other projects import it | A small public part, and the rest marked as internal |
| **Scripts** | Each one is launched by hand or by a timer | One file for each task. What two of them repeat, in a module. If one decides something delicate, that part in a function that only receives and returns data |
| **Website of content** | It publishes text and images | One folder with what is published and nothing else. Sources, tools and drafts, outside it. No layers |
| **Configuration** | Other programs read its files | The same folders as in the place where they are installed, and one way to install them. No layers |
| **Notes or data** | People read it, or a program loads it | Folders by subject, an index, and one place for each fact. No layers |

A project that starts from zero: ask what it will decide and what it will talk to, and propose only the folders of its first phase.

## 2. Look at what hurts
Look for facts, with their file or their number. Do not judge by the names of the folders:
- **Who uses whom.** The imports between its own files: circles, and decisions that import a database, the web, a screen or a tool.
- **Where the decisions are.** Rules, amounts, dates or states calculated inside a screen, a query or a script that also reads and writes.
- **What it costs to test.** Tests that need the network, a browser or a real file to check a decision.
- **What changes together.** Files that Git shows in the same commits and live far apart, or the same thing written in several places.
- **What already works**, and only needs protection.

If there is nothing that hurts, say so, and go to the proposal with the files where they are.

## 3. Propose, and stop
In the language of the user, and short enough to read in two minutes:
1. **What it is and what hurts**, with the two or three facts that weigh most.
2. **The structure**: each part, what it has, and what it can use. Say where the files that exist today would go. Prefer to name files in a layer before moving them.
3. **Which rules will fail by themselves**, and how many violations there are today.
4. **What was discarded** and why, with "leave it as it is" among the options.
5. **What it costs**: the steps in order, each one useful by itself, and what could break.

Ask for one decision: yes, no or what to change. Do not write or move anything until they clearly say yes.

## 4. Write what was decided
With the yes, and not before:
- **The decision** in `docs/ARCHITECTURE.md`, from `ARCHITECTURE_TEMPLATE.md` in `.agents/templates/` or `templates/`. `approved_with` has the words of the user. If the project already describes its design in another document, add it there and use that path in the checks.
- **The rules**, each one with steps 2 to 5 of `create-rule`. For layers, start from `LAYERS_TEMPLATE.md`: it has a check for Python and another for JavaScript and TypeScript. In the projects without layers, what is usually worth checking is that nothing is published that should not be, that links and paths exist, and that a copy is the same as its original.
- **What moves** is another change: propose `rpi-plan`, one phase at a time, with the tests passing before and after. The old violations wait in the baseline.

Finish by telling the user what is protected from today, what is in the baseline and which step you would do first.
