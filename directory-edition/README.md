# Exhibit, directory edition

> **Exhibit A: proof your agent actually did it.**

AI coding assistants say "done" when the build is green. For data work, a green build proves little: a model can build, pass its tests and still drop rows, duplicate keys or leave money out of a total.

With Exhibit, your agent:
- sets checkable criteria before its first edit, so what "done" means is settled before the work starts;
- proves each one with saved output;
- checks the data behind any change to tables or models;
- ends with a verdict that follows from the evidence, so you can see what was proved and what still needs a look.

This edition is the method as instructions only: Markdown and JSON, with no code. It works with your project's own tools: the agent runs the tests and queries your project already has. Beyond the work you ask for, it writes only to `.evidence/` in your project, and to `exhibit.yml` if you ask it to.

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
| 1 | `total()` returns 0 for an empty cart | `<the project's cart tests>` | PASS | 14 passed · logs/01-tests.log |
| 2 | `SUM(item_total)` in `fct_orders` equals `SUM(amount)` in `stg_order_items` | `<a reconciling query>` | PASS | 281,059.25 in both · q/02-reconcile.csv |
| 3 | The Export button shows at desktop and phone sizes | screenshot | UNVERIFIED (no phone size here) | the desktop screenshot in shots/ |

The verdict comes from the rows, never from the agent's confidence:

| Verdict | What it means for you |
|---|---|
| `DONE` | Every criterion was proved after the last edit |
| `DONE WITH N UNVERIFIED` | Nothing failed, but N criteria couldn't be checked here. They're listed on the `Need to check separately:` line |
| `NOT DONE` | At least one check failed. The agent says which, and why |
| `BLOCKED` | The agent can't go on without you. The `Needs:` line says what it needs, such as access to a schema |

## How to use it

1. **Set it up, if you like:** run `/exhibit:init` in your project. It asks whether task folders should be shared through Git, writes `exhibit.yml` and the evidence folder's `.gitignore`, and suggests the keys and sources for your data checks. You can skip this: the method works without it.
2. **Work as usual.** Ask for a change to code, SQL, dbt models, pipelines or UI, and the `exhibit` skill comes in on its own. To be sure, say "use Exhibit".
3. **Read the verdict.** Check the rows listed under `Need to check separately:` yourself. `/exhibit:report` shows the latest evidence, and `/exhibit:pr` turns it into a pull request description.

Small changes stay quick. A change to code only, in at most 3 files besides tests, gets one to three criteria.

A check that passed can be given again instead of run again, while nothing it reads has changed. Add `[reads: src/**]` after `test` or `check` in the criteria, or list it in `exhibit.yml`'s `reuse` list. Its row then says `Given again: nothing it reads changed` and cites the earlier log, so an edit to the README doesn't mean a second build.

## What you get

| Part | What it does |
|---|---|
| `exhibit` skill | On any task that changes code, SQL, dbt models, pipelines or UI: frozen criteria first, baselines for data, fresh checks after the last edit, an evidence table, and a verdict worked out from its rows |
| Data checks | Row counts, unique and non-null keys, and reconciliation with the source. There are SQL guides for 10 databases: Snowflake, BigQuery, Databricks, Redshift, Postgres, MySQL, MariaDB, SQL Server, Oracle and DuckDB, plus dbt projects |
| UI checks | One criterion for each visible outcome, each proved by a screenshot the agent opens |
| `/exhibit:init` | Sets up `exhibit.yml` and the evidence folder's `.gitignore` |
| `/exhibit:report`, `/exhibit:pr` | Show the latest evidence, or turn it into Markdown for a pull request |

**What you need:** Claude Code, and the tools your project already uses to test and query, such as its test runner, dbt or its database's own query tool. Exhibit adds no tools of its own. Use this edition or the main Exhibit plugin, not both: they share command names.

## What this edition leaves out

This edition is the method only. The [main Exhibit plugin](https://github.com/nageshnaik92/exhibit#readme) also does these, with code that runs in Claude Code. If you ask for one here, the agent tells you it's left out and carries on with the method.

| Left out | What it does in the main plugin |
|---|---|
| Completion check | Sends the agent back when it says "done" without complete, current evidence |
| Command record | Keeps a record of each command the agent ran and each file it changed |
| Limits | Stops a command that keeps failing the same way, and long runs |
| Accepting unproved work | Records your decision, with who, when and why |
| Commit checks | Checks before a commit or a push that the agent's work has evidence |
| Test documents | Keeps the requirements, test cases and test report up to date |
| Instructions file | Writes the instructions file that every coding assistant reads |

## Questions

**What if the agent can't check something?** It marks the row `UNVERIFIED`, says why and lists it for you, rather than guessing. That might be a phone size it can't open, or a production table it can't reach.

**Can I keep the agent out of the project documents?** Yes. With `documents: false` in `exhibit.yml`, it leaves `docs/` alone. The criteria, the checks and the verdict stay the same.

**Can I accept work that isn't fully proved?** That's your call: the verdict tells you what wasn't proved. The agent is told never to call such work done, or to press you to accept it.

**Does it change my data?** No. Checks only read. The SQL guides open each database read-only where the tool allows.

**How do I remove it?** Remove it from Claude Code's plugin list. `.evidence/` is yours to keep or delete.


## Privacy

**Exhibit collects nothing and sends nothing.** It has no server, account or telemetry. This edition contains no code. Everything it has the agent write is a file in your own project:

| What | Where | Who sees it |
|---|---|---|
| Criteria, evidence, screenshots, command output, and the data checks' queries and results, with your name on each task's `By:` line | `.evidence/` | Only you, unless you choose to share it |
| The team's rules, only when you ask | `exhibit.yml` | Anyone who can see your repo, once committed |

- Checks run your project's own commands with your own tools. Those can use the network if your project does. Exhibit itself connects to nothing.
- Data checks save counts, sums and keys, not other columns, so customer details stay out of the evidence.
- The agent is told to keep sign-in values and personal details out of the evidence, and to mask any `mask:` patterns you set. Delete `.evidence/` at any time.

## Terms of use

Exhibit is free and open source under the MIT licence. It's provided as is, without warranty: see [LICENSE](LICENSE). There's no service, account or charge. You review what the agent changes, as you would any change to your project.
