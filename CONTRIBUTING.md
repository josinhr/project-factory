# How to propose a change

Issues and pull requests are welcome. For something large, open an issue first: what the first version leaves out, and why, is in [Next steps](docs/ARCHITECTURE.md#next-steps) and [Discarded](docs/ARCHITECTURE.md#discarded).

You need what [the README](README.md#what-you-need) asks for, without `gh` and Claude Code, and Node.js 22.20 or later. In your copy:

```sh
ln -s ../../.githooks/pre-commit .git/hooks/pre-commit   # once: the quick checks, before each commit
python3 scripts/verify.py --quick                        # what the hook runs: some 10 seconds
python3 scripts/verify.py                                # everything, once at the end: 15 to 30 minutes. GitHub runs it too
PYTHONPATH=src python3 -m unittest tests.test_start      # only one file of tests
```

- The tests use a fake agent and a fake GitHub, in temporary folders: they spend nothing and do not touch your settings.
- Each fix has a test that fails without it. What stops an agent has a test that tries to get past it.
- The rules are in [`AGENTS.md`](AGENTS.md): which part can use which one, how large `src/` can be, and the languages. How it works is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- No names, paths or projects of real people, also in the tests. A key in a test is invented, and written in pieces.
- To report a security problem, do not open an issue: see [`SECURITY.md`](SECURITY.md).
