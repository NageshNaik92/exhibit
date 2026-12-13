---
name: exhibit
description: Use on any task that changes code, SQL, dbt models, pipelines or UI, before claiming it is done, fixed, passing or complete. Requires frozen acceptance criteria up front and an evidence table (commands, exit codes, query results, screenshots) before any completion claim. Data changes need reconciliation evidence.
---

# Exhibit: prove it before you say it

## The rule

**No completion claim without an `EVIDENCE.md` that covers every criterion.**

"Done", "fixed", "works", "all tests pass", "ready" and ✅ are all claims. So is any sentence that implies the work is finished. If you haven't run the check since your last edit, you don't know the answer, so don't state one.

Skip this skill only when the task changes no files and no data, such as answering a question.

Work through the six steps in order. Each task gets one folder:

```
.evidence/<YYYYMMDD-HHMM>-<slug>/
  CRITERIA.md    written before the first edit
  EVIDENCE.md    written after the last check
  q/             queries and their results
  shots/         screenshots
  logs/          command output
```

Use local time and a short slug of lowercase letters, digits and hyphens, for example `.evidence/20261213-0930-order-totals/`. Put it at the repo root. Don't commit `.evidence/` unless the user asks.

## Step 1: Freeze the criteria

Do this **before your first edit**. Reading code to understand the task is fine.

Create `CRITERIA.md` from [templates/CRITERIA.md](templates/CRITERIA.md). Write numbered criteria, one line each. Each one must be checkable: someone else could run a check and get a yes or no.

- Weak: `Totals are correct`
- Checkable: `SUM(item_total) in fct_orders equals SUM(amount) in stg_order_items`

Cover what the user asked for, plus what must not break.

**Data tasks** (SQL, dbt models, pipelines, loads): for each affected table, also add these unless they can't apply:
- Row count matches the baseline, or the change is explained
- The key is unique
- The key is never null
- Keys reconcile with the source table in both directions

**UI tasks**: add one criterion per visible outcome.

The criteria are now frozen. If one has to change, edit it and add a `Changed:` line saying what changed and why. Never change a criterion because the work failed it.

## Step 2: Capture baselines (data tasks)

Before you change anything, record the row count, distinct key count and null key count of each affected table in `q/00-baseline.csv`. You can't recover "before" afterwards.

If you can't get a baseline, put the reason on the `Baselines:` line, for example `Baselines: none (new model)`. For tasks that don't touch data, write `Baselines: n/a (no data change)`.

## Step 3: Do the work

Make the change. If you discover a requirement, add a criterion and a `Changed:` line.

## Step 4: Verify fresh

After your **last edit**, for each criterion:

1. Choose a check that would fail if the criterion were false.
2. Run it now. Results from before the last edit don't count.
3. Save the raw output in the task folder. For commands, include the exit code.
4. Read the output, then decide the result.

A passing build isn't evidence that the numbers are right. A screenshot you haven't opened isn't evidence of anything.

Checks must be read-only: never modify or delete data to verify it. Keep credentials and real customer records out of saved output. Prefer counts and keys.

If you write a script to run a check, save it in the task folder so someone else can rerun it.

If a check fails, go back to Step 3, then run **all** the checks again.

## Step 5: Write EVIDENCE.md

Remove any temporary files your checks left behind, then get the fingerprint:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py" fingerprint
```

If `python3` isn't available, use `python` or `py -3`. If the path doesn't exist, which is normal in agents other than Claude Code, look for `scripts/exhibit.py` two folders above this skill's folder. If it isn't there either, the fingerprint is unavailable.

The output must be a string of 12 or more hex characters. If you get anything else, such as an error or a version number, write `Fingerprint: UNAVAILABLE`. Never make one up or compute your own.

Create `EVIDENCE.md` from [templates/EVIDENCE.md](templates/EVIDENCE.md), with one row per criterion and the same numbers. The exact format is in [references/evidence-format.md](references/evidence-format.md). Read it the first time you write a table.

`Result` has only three allowed values:

| Result | Use when |
|---|---|
| `PASS` | You ran the check after the last edit and the output proves the criterion |
| `FAIL` | The check ran and the criterion isn't met |
| `UNVERIFIED (<reason>)` | You couldn't run the check, and you say why |

"Should pass", "passes locally" and "partially" aren't results. An honest `UNVERIFIED` is always better than a guessed `PASS`.

## Step 6: Take the verdict from the rows

You don't choose the verdict. Work it out from the table:

| Rows | Verdict |
|---|---|
| Work can't continue without the human | `BLOCKED`, plus a `Needs:` line |
| Any `FAIL` | `NOT DONE` |
| No `FAIL`, at least one `UNVERIFIED` | `DONE WITH N UNVERIFIED`, plus a `Check by hand:` line |
| All `PASS` | `DONE` |

Use the first line that applies. **Never write `DONE` with a `FAIL` or `UNVERIFIED` row.** Worked examples are in [references/verdicts.md](references/verdicts.md).

Then end your final message with the evidence table, the verdict line, any `Check by hand:` or `Needs:` line, and the path to the task folder. What you say around the table must agree with the verdict.

If you edit or delete any project file after this, the evidence is stale. Go back to Step 4.

## When you're stuck

Don't lower the bar and don't loop. Write the verdict `BLOCKED` with a `Needs:` line that says exactly what you need from the human, such as `Needs: read access to the ANALYTICS.RAW schema`.

## Subagents

A subagent saying "success" is a claim, not evidence. Read the diff and open the proof files yourself before you write `PASS`. If you can't, rerun the check.

## With superpowers

If the superpowers plugin is installed, keep using it. Exhibit's table is the output format for its `verification-before-completion` step, so verify once and record it here.

## Before you claim anything

If you catch yourself thinking "this is too small to check" or "it's obviously fine", read [references/red-flags.md](references/red-flags.md).
