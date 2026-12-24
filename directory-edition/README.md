# Exhibit, directory edition

> **Exhibit A: proof your agent actually did it.**

Coding agents say "done" when the build is green. For data work, a green build proves little: a model can build, pass its tests and still drop rows, duplicate keys or leave money out of a total. Exhibit makes the agent set checkable criteria before it starts, prove each one with saved output, check the data behind any change to tables or models, and give a verdict that follows from the evidence.

This edition is the method as instructions only: Markdown and JSON, with no scripts and no hooks. Its `build-gates` skill can also build Exhibit's gates in your project, from exact specs, with your approval at each step. The full plugin, with the gates already built in, is the [main Exhibit plugin](https://github.com/nageshnaik92/exhibit#readme).

## Install

In Claude Code, open `/plugin`, find **exhibit** in the plugin directory, and install it. Don't install this edition and the main Exhibit plugin together: they use the same names.

## What you get

| Part | What it does |
|---|---|
| `exhibit` skill | On any task that changes code, SQL, dbt models, pipelines or UI: frozen criteria first, baselines for data, fresh checks after the last edit, an evidence table, and a verdict worked out from its rows. Data checks for row counts, unique and non-null keys, reconciliation with the source, and SQL guides for 10 databases |
| `build-gates` skill | Builds the gates below in your project, only when you ask: `/exhibit:build-gates` |
| `/exhibit:init` | Sets up `exhibit.yml` and the evidence folder's `.gitignore` |
| `/exhibit:report`, `/exhibit:pr` | Show the latest evidence, or turn it into Markdown for a pull request |
| `/exhibit:accept <why>` | Accepts unproved work, once the accept gate is built |
| `/exhibit:agents-file` | Writes or updates `AGENTS.md`, showing a draft first |

## The gates

Without the gates, the agent follows the method by agreement. With them, code in your project checks its work. `/exhibit:build-gates` builds whichever you choose:

| Gate | What it does |
|---|---|
| Stop gate | Sends the agent back when it says "done" without complete, current evidence: no evidence, files changed since, a cited command that never ran, proof older than the last edit, criteria changed silently, or a verdict that doesn't follow from the rows. At most 3 times per request, or only warns, as you choose |
| Ledger | Records each command the agent ran and each file it changed, with output kept only as hashes, so the stop gate checks what really happened |
| Limits | Stops a command that keeps failing the same way, tells the agent to stop and report after 400 commands and edits in one request, and warns about going in circles or a token budget |
| Accept | Records your decision to accept unproved work, with who, when and why, in `docs/testing/accepted/` |
| Fingerprint | Tells whether files changed after the checks |
| Evidence check | Checks `EVIDENCE.md`: every criterion covered, proof files present, results allowed, the verdict right, no secrets and no SQL that writes |
| Check runner | Runs a check and saves its output with the exit code; refuses commands that would change or delete data; masks secrets; skips a check when nothing has changed |
| Commit hooks | Two Git hooks, which Git runs whoever commits. pre-commit is a quick check, with no tests, that the agent's work has evidence; a person's own commits are never stopped. pre-push runs every `[keep]` test from every task, the full check that day-to-day verifying leaves out |

How it works:
1. It asks which gates to build, and whether the hooks go in the team's settings or only yours.
2. Your agent writes the gate program in `.exhibit/gates/`, using only the standard library of Python or Node. Nothing is installed or downloaded.
3. It tests the program against every conformance case in the specs. The specs give exact patterns and messages, so every build behaves the same way.
4. It shows you the exact settings change and writes it only after your yes.
5. If you chose the commit hooks, it shows them and the folder Git runs hooks from, and writes them only after your yes. Hooks aren't shared through Git: each person installs their own.

The code is yours: read it, review it, commit it. To remove the gates, delete their hook entries from the settings file, the `.exhibit/gates/` folder and any Git hook that holds Exhibit's marker line. The Claude Code hooks run only in Claude Code. In other agents, the skill can still use the gate program's `fingerprint`, `run` and `check` commands, `check` and `prepush` can run in CI, and Git runs the commit hooks whoever commits.

## Privacy

**Exhibit collects nothing and sends nothing.** It has no server, account or telemetry. This edition contains no code. Everything the agent writes is a file in your own project:

| What | Where | Who sees it |
|---|---|---|
| Criteria, evidence, screenshots, command output, and the data checks' queries and results | `.evidence/` | Only you, unless you choose to share it |
| With the gates: each command the agent runs, its exit code, and the path and hash of each file it edits | `.evidence/.ledger/` | Only you. Git ignores it |
| With the gates: your decisions to accept unproved work, with your Git name | `docs/testing/accepted/` | Anyone who can see your repo |
| With the gates: the gate program, and its hook entries in your Claude Code settings | `.exhibit/gates/`, `.claude/settings.json` or `.claude/settings.local.json` | As you choose |
| With the commit hooks: the two hooks, and the logs of each full check | The folder `git rev-parse --git-path hooks` names; `.evidence/prepush/` | Only you |

- The stop gate reads the agent's last message to see whether it says the work is done. The message isn't stored.
- Checks run your project's own commands with your own tools. Those can use the network if your project does. The gates connect to nothing.
- Data checks save counts, sums and keys, not other columns, so customer details stay out of the evidence.
- The check runner masks private keys, well-known tokens, passwords in database addresses, and any `mask:` patterns you set. It can't recognise every secret. Delete `.evidence/` at any time.

## Licence

MIT. See [LICENSE](LICENSE).
