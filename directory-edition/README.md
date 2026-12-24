# Exhibit, directory edition

> **Exhibit A: proof your agent actually did it.**

Coding agents say "done" when the build is green. For data work, a green build proves little: a model can build, pass its tests and still drop rows, duplicate keys or leave money out of a total.

With Exhibit, your agent:
- sets checkable criteria before it starts;
- proves each one with saved output;
- checks the data behind any change to tables or models;
- ends with a verdict that follows from the evidence, so you can see what was proved and what still needs a look.

This edition is the method as instructions only: Markdown and JSON, with no scripts and no hooks. If you want code in your project to hold the agent to it, its `build-gates` skill can build Exhibit's gates there, with your approval at each step.

## What you'll see

At the end of a task, the agent's message closes with lines like these:

```
VERDICT: DONE WITH 1 UNVERIFIED
Need to check separately: #3 Export button on a phone
Evidence: .evidence/20261213-0930-priya-shah-order-totals/
```

The evidence folder holds the criteria, the saved output of every check and an `EVIDENCE.md` table, one row per criterion:

| # | Criterion | Check | Result | Proof |
|---|---|---|---|---|
| 1 | `total()` returns 0 for an empty cart | `npm test -- cart` | PASS | 14 passed · logs/01-tests.log |
| 2 | `SUM(item_total)` in `fct_orders` equals `SUM(amount)` in `stg_order_items` | `dbt show --inline "…"` | PASS | 281,059.25 in both · q/02-reconcile.csv |
| 3 | The Export button shows at desktop and phone sizes | screenshot | UNVERIFIED (no phone size here) | shots/3-desktop.png |

The verdict comes from the rows, never from the agent's confidence:

| Verdict | What it means for you |
|---|---|
| `DONE` | Every criterion was proved after the last edit |
| `DONE WITH N UNVERIFIED` | Nothing failed, but N criteria couldn't be checked here. They're listed on the `Need to check separately:` line |
| `NOT DONE` | At least one check failed. The agent says which, and why |
| `BLOCKED` | The agent can't go on without you. The `Needs:` line says what it needs, such as access to a schema |

## How to use it

1. **Install it.** In Claude Code, open `/plugin`, find **exhibit** in the plugin directory, and install it. Don't install this edition and the main Exhibit plugin together: they use the same names.
2. **Set it up, if you like:** run `/exhibit:init` in your project. It asks whether task folders should be shared through Git, writes `exhibit.yml` and the evidence folder's `.gitignore`, and suggests the keys and sources for your data checks. You can skip this: the method works without it.
3. **Work as usual.** Ask for a change to code, SQL, dbt models, pipelines or UI, and the `exhibit` skill comes in on its own. To be sure, say "use Exhibit".
4. **Read the verdict.** Check the rows listed under `Need to check separately:` yourself. `/exhibit:report` shows the latest evidence, and `/exhibit:pr` turns it into a pull request description.

Small changes stay quick. A change to code only, in at most 3 files besides tests, gets one to three criteria.

## What you get

| Part | What it does |
|---|---|
| `exhibit` skill | On any task that changes code, SQL, dbt models, pipelines or UI: frozen criteria first, baselines for data, fresh checks after the last edit, an evidence table, and a verdict worked out from its rows |
| Data checks | Row counts, unique and non-null keys, and reconciliation with the source. There are SQL guides for 10 databases: Snowflake, BigQuery, Databricks, Redshift, Postgres, MySQL, MariaDB, SQL Server, Oracle and DuckDB, plus dbt projects |
| UI checks | One criterion for each visible outcome, each proved by a screenshot the agent opens |
| `/exhibit:init` | Sets up `exhibit.yml` and the evidence folder's `.gitignore` |
| `/exhibit:report`, `/exhibit:pr` | Show the latest evidence, or turn it into Markdown for a pull request |
| `/exhibit:accept <why>` | Accepts unproved work, once the accept gate is built |
| `/exhibit:agents-file` | Writes or updates `AGENTS.md`, showing a draft first |
| `build-gates` skill | Builds the gates below in your project, only when you ask: `/exhibit:build-gates` |

**What you need:** Claude Code, and the tools your project already uses to test and query: a test runner, dbt or a database's own command-line tool. The gates also need Python 3.8 or later, or Node. Nothing else is installed or downloaded.

## The gates (optional)

Without the gates, the agent follows the method by agreement. With them, code in your project checks its work. `/exhibit:build-gates` builds whichever you choose:

| Gate | What it does |
|---|---|
| Stop gate | Sends the agent back when it says "done" without complete, current evidence. That covers: no evidence; files changed since; a cited command that never ran; proof older than the last edit; criteria changed silently; or a verdict that doesn't follow from the rows. You choose whether it sends the agent back at most 3 times per request, or only warns |
| Ledger | Records each command the agent ran and each file it changed, with output kept only as hashes, so the stop gate checks what really happened |
| Limits | Stops a command that keeps failing the same way. After 400 commands and edits in one request, tells the agent to stop and report. Warns about going in circles or about a token budget |
| Accept | Records your decision to accept unproved work, with who, when and why, in `docs/testing/accepted/` |
| Fingerprint | Tells whether files changed after the checks |
| Evidence check | Checks `EVIDENCE.md`: every criterion covered, proof files present, results allowed, the verdict right, no secrets and no SQL that writes |
| Check runner | Runs a check and saves its output with the exit code. Refuses commands that would change or delete data, masks secrets, and skips a check when nothing has changed |
| Commit hooks | Two Git hooks, which Git runs whoever commits. pre-commit is a quick check, with no tests, that the agent's work has evidence; a person's own commits are never stopped. pre-push runs every `[keep]` test from every task, the full check that day-to-day verifying leaves out |

How it works:
1. It asks which gates to build, and whether the hooks go in the team's settings or only yours.
2. Your agent writes the gate program in `.exhibit/gates/`, using only the standard library of Python or Node.
3. It tests the program against every conformance case in the specs. The specs give exact patterns and messages, so every build behaves the same way.
4. It shows you the exact settings change and writes it only after your yes.
5. If you chose the commit hooks, it shows them and the folder Git runs hooks from, and writes them only after your yes. Hooks aren't shared through Git: each person installs their own.

The code is yours: read it, review it, commit it. The Claude Code hooks run only in Claude Code. In other agents, the skill can still use the gate program's `fingerprint`, `run` and `check` commands. `check` and `prepush` can run in CI, and Git runs the commit hooks whoever commits.

## Questions

**What if the agent can't check something?** It marks the row `UNVERIFIED`, says why and lists it for you, rather than guessing. That might be a phone size it can't open, or a production table it can't reach.

**Can I accept work that isn't fully proved?** Yes: with the gates built, run `/exhibit:accept` with your reason. Only you can do this: the agent is told never to run it or to press you to.

**Does it change my data?** No. Checks only read. The SQL guides open each database read-only where the tool allows. With the gates, the check runner refuses commands that would change or delete data.

**How do I remove it?** Uninstall the plugin in `/plugin`. If you built the gates, also delete:
- their hook entries from your Claude Code settings file;
- the `.exhibit/gates/` folder;
- any Git hook that holds Exhibit's marker line.

`.evidence/` is yours to keep or delete.

**Where's the version with the gates already built?** In the [main Exhibit plugin](https://github.com/nageshnaik92/exhibit#readme), which you install from its own marketplace.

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

## Terms of use

Exhibit is free and open source under the MIT licence. It's provided as is, without warranty: see [LICENSE](LICENSE). There's no service, account or charge. You review what the agent changes, as you would any change to your project.
