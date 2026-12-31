# Plan Guidelines

How a plan is shaped, whatever the medium it is stored in. Write the shortest plan that a person can approve or reject: they read it together with the specs.

## Amount of phases

Let the user choose between different alternatives for the amount of phases suggesting the tasks that will be implemented in each phase, and say which one you recommend:

- Minimum (1).
- Intermediate (1-3).
- Very granular (+3).

## Public contracts

Specify the public contracts to be created/modified/deleted on each phase task.

It is important to ask for the public contracts to be considered. If the user does not provide them, make suggestions based on the task description.

Types of public contracts to be considered:

- API endpoints and commands, with what they receive and return.
- Application services and the methods signatures of each one of them.
- Domain events and the attributes of each one of them.
- Test suites and all the test cases inside each one of them.
- Database schemas and the tables inside each one of them.
- Text copies shown to end users in the UI or emails.

If there is a public contract type without any change, avoid mentioning that contract type in the plan.

Write them inside their phase, in a code block and in the language of the code. Only what others can see: not how it is built inside.

## Plan sections

The plan should contain the following sections:

- Goal
- Decisions
- Phases (IMPORTANT: each phase should be a vertical slice of the task)
  - Description (brief description of the phase)
  - Public contracts of the phase
  - Tests of the phase
  - To-do actions list (checkboxes list of actions to complete the phase)
- Next step

## Considerations for each plan section

### Goal section

- Write it short and concise. It should be 1-3 sentences that summarize the goal of the task.
- If the task comes from an issue, end with its number: `Issue: #12`, or `Issue: owner/repo#12` if it is of another repository.

### Decisions section

- One line for each choice or assumption that the user did not state. Name the alternative that you discarded only when it is not evident.
- The last line says what the change leaves for another one, so that nobody waits for it.

### Phases section

- Use vertical slices of the task to create the phases.
  - Vertical slices: Agile software development approach that implements a functional feature from end-to-end. Span UI, backend logic, and database changes in a single phase rather than building technical layers separately.
  - Incorrect: Create the endpoint controller in Phase 1 and the service class it invokes in Phase 2.
  - Incorrect: Add the UI action handler in Phase 1 and the backend endpoint it invokes in Phase 2.
  - Correct: If you have to implement a form for editing some user data, create the happy path layers (form component and its tests, backend logic and its tests, database schema) in Phase 1 (only for the happy path). Use following phases to add the validation rules for corner cases and their corresponding tests.
  - Correct: If we want to implement a new feature for suggesting courses to users based on the courses they have marked as favorite, phase 1 should implement the "mark as favorite" feature (including its tests), and phase 2 should implement the "suggest courses" feature (including its tests).
- Each phase must contain its description and the to-do actions list.
- Split the task into as many phases as needed to make them easier to review and merge. Do not mix multiple responsibilities in the same phase. For instance, avoid adding the required dependencies in the same phase as the first use case implementation.
- Parts that are only useful together are one phase.
- We must be able to commit and push the code for each phase without breaking the build. The tests must pass, the added code makes sense as its own isolated unit, and it can go to production alone without leaving data in a wrong state.
- Prioritize early feedback loops. Phase 1 should always produce something the user can see, interact with, or run. For example, when creating a new frontend page, Phase 1 should deliver a navigable page (even with incomplete or placeholder content) rather than preparing all the data/content first. This lets the user validate direction early and course-correct before investing in polish.
- Say how each phase is tested, before its to-do list: which test files, and what each one proves, not every case.
  - One test for each thing that the user can do, through the same door as them (the screen, the command or the endpoint). Small ones for the rules, on the service or function that decides, with one value of each kind and the ones at the limits.
  - Do not prove the same thing twice in two places. Say what is left without a test, and why.
  - Between two repositories, test the contract that they share, and not both of them running together.
- Link the files and folders to the actual code in the repository to make it easier for the user to review the context. Do it in the task that needs them and from the root, `[orders.py](/src/orders.py)`, because the plan moves when it is archived.
- If a phase moves or deletes stored data, one of its tasks says how to undo it.
- Each phase must end up with the following two tasks (in this order):
  1. "Verify the changes in terms of typechecking, linting and tests using the project's verification command (look it up in the AGENTS.md file or the project configuration). Then try the phase in the running application, or run its command. Fix issues if any."
  2. "STOP. Present the changes to the user for review and suggest commit messages (or pull request titles, when the phases are implemented through pull requests). Do NOT proceed to the next phase until the user explicitly asks."

### Next step section

- Write it short and concise. It should be a single sentence that summarizes the next step to be taken to complete the task. That is, which phase should be completed next.

## Logical reasoning

- Use AGENTS.md file as a reference while:
  - Proposing application services, domain events, tests, etc.
  - Following code conventions and architecture decisions (all inside the docs/ directory).
  - Determining the test suites and tests cases to be created/modified/deleted.
- Use the available agent tool such as `AskUserQuestion` or `functions.request_user_input_async` to offer several alternatives for the user to choose from and ask questions.

## Writing

- Write the plan and its specs in the language of the specs of the project, even if you are having a conversation with the user in another language. If there are no specs yet, use the language of its documents. The other titles of the plan and the two last tasks of each phase are in that language too. These stay in English, because programs read them: the frontmatter, `## Goal`, `## Phase N:`, and in the specs the fixed headings, `SHALL`, `MUST`, `WHEN` and `THEN`. After `### Requirement:` and `#### Scenario:`, the name is in the language of the project.
- Write each task as `- [ ]`, and not in a numbered list: some programs that read plans do not see those.
- Avoid making clarifications using the `—` character. Example: "- `BlogArticleCard` — Component rendering an article card". Use alternatives such as the standard `-` character, or `:`. Example:"- `BlogArticleCard`: Component rendering an article card."
