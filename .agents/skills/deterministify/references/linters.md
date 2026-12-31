# Linters

For [`deterministify`](../SKILL.md) and [`create-rule`](../../create-rule/SKILL.md), when a language has no linter in the check command, or its linter has rules for probable mistakes that are off.

## Propose one

- Propose a linter for each language with code of its own that has none, even if no convention needs it: its built-in rules for probable mistakes and security are worth it by themselves. Not the ones with a line ``**No linter:** `<language>` `` in `AGENTS.md`: the user has already said no, so only name them in the report.
- If the machine does not have it, ask before you download and run it, with its name, the exact version that would stay in the check command, and its date, more than a week ago. It is a program from the internet, and it only counts what it finds today, with nothing installed in the project (`uvx`, `npx`). That yes is only to count: to leave it in the check command, also with `uvx`, is the proposal, and needs its own. Without a clear yes, do not run it, and say that the problems are not counted.
- The proposal says which conventions its rules cover, and that without it they would be tests of your own; how many problems it finds today with the rules below; and one real example.
- While the user has not answered, it counts as installed when you choose a mechanism: a convention that one of its rules covers waits, and is not written as a test in the meantime.
- If they say no, write it in `AGENTS.md`, outside the marked block, with their reason, so that nobody proposes it again: ``- **No linter:** `<language>`, <reason>``.

An installed linter with rules for probable mistakes that nobody turned on: turn on the ones that about twenty files or fewer break, as one convention for each tool, and never one that the team turned off by name. If no tool reports the mistakes of a framework when you try one (a component that is not imported), its plugin is a dependency to propose.

## Choose the rules

Start from the short list, the mistakes that are nearly always real. With whole families on, new code written like the code of today fails.

- **Python**, Ruff:

  ```toml
  [lint]
  select = ["F", "E7", "E9", "B", "RUF", "S", "PLE", "PLW", "PLR0124", "PLR0133"]
  ignore = [
      # another way to write the same
      "E701", "E702", "E731", "E741", "B007", "B009", "B010", "B904", "B905", "PLW0108", "PLW0603", "PLW2901",
      "RUF005", "RUF007", "RUF010", "RUF012", "RUF015", "RUF017", "RUF019", "RUF021", "RUF022", "RUF023",
      "RUF036", "RUF037", "RUF041", "RUF046", "RUF051", "RUF057", "RUF058", "RUF059",
      "RUF001", "RUF002", "RUF003", # letters and signs of other languages
      "RUF100", # a permission for a rule that is off here
      # each time that a program, an address, an XML, a random number or a hash is used
      "S603", "S607", "S310", "S314", "S311", "S324",
      # nearly always on purpose: an assert, going on after a small error, looking at the exit code later
      "S101", "S110", "S112", "PLW1510",
  ]
  ```

- **Shell**, ShellCheck with `-S info`: without it, it also warns about style.
- **JavaScript and TypeScript**, ESLint with its recommended rules, and the names of the browser or of Node from the package `globals`: a list written by hand is never complete.
- **Another language**: the rules that its linter calls errors or recommended, and none of style.

Then fit it to the project, before you count the baseline:

1. If a rule warns about something that the project does on purpose, turn that rule off, with the reason next to it. The baseline is only for what somebody would correct.
2. Run the rules on earlier versions of the files too (`git show <commit>:<path>`, in a temporary folder). A warning that comes back again and again is usually a habit of the project, and not a mistake: look at it as in 1.

## Run it

- **Names of files go with `./` before them, or after `--`.** If not, a file called like an option is one: `--rcfile=off.sh` turns off ShellCheck, and `--output-file=x` makes Ruff write. Try it with a file with such a name.
- **A program without an extension** is found by its first line (`#!/…`), each time: a list written by hand gets old. In one folder there can be several languages, so each file goes to the linter of its first line.
- **See each linter fail** on a file with a mistake: one of another version can end with `0` and look at nothing, such as the `qmllint` of Qt 5 with files of Qt 6.
- **With a time limit**: a linter can hang, and then the hook never ends.
- **Without network**, `uvx` and `npx` fail with an error that looks like one of the code. Start each linter once before you check, and if that fails, say that it is the network.
