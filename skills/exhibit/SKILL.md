---
name: exhibit
description: Use on any task that changes code, SQL, dbt models, pipelines or UI, before claiming it is done, fixed, passing or complete. Requires frozen acceptance criteria up front and an evidence table (commands, exit codes, query results, screenshots) before any completion claim. Data changes need reconciliation evidence.
---

# Exhibit: prove it before you say it

## The rule

**No completion claim without an `EVIDENCE.md` that covers every criterion.**

"Done", "fixed", "works", "all tests pass", "ready" and ✅ are all claims. So is any sentence that implies the work is finished. If you haven't run the check since your last edit, you don't know the answer, so don't state one.

Skip this skill only when the task changes no files and no data, such as answering a question.

Work through the six steps in order. Each task gets its own private folder. The project has one combined checks file, which is shared:

```
.evidence/
  CHECKS.md      shared    every [keep] criterion in the project and how to check it
  checks/        shared    scripts and queries those checks need
  <YYYYMMDD-HHMM>-<user>-<task>/    private, one per task
    CRITERIA.md    written before the first edit
    EVIDENCE.md    written after the last check
    q/             other queries, and all query results
    shots/         screenshots
    logs/          command output
```

Put `.evidence/` at the repo root. To name a task folder, use local time, then who is doing the task, then a short task name, in lowercase letters, digits and hyphens only: `.evidence/20261213-0930-priya-shah-order-totals/`.

**Record who did it.** Use the first of these that gives a name:

1. The Git name, from `git config user.name`
2. The name the user has given you: they wrote it as their own name in this conversation, or it's in the name field of their profile or their saved instructions
3. Their computer login, from `whoami`, without any domain before a `\`. Skip shared logins such as `root`, `admin` or `runner`
4. `unknown`

**Never work a name out** from an email address, a file path, an account ID or a repo owner, even if it looks obvious. If you can't point to where the name was given, go to the next source. Don't stop to ask for one.

Use the name in the folder name as above, and in full on the `By:` line of `CRITERIA.md` and `EVIDENCE.md`. If it didn't come from Git, add one of these three labels, exactly as written: `(from chat)`, `(from profile)` or `(computer login)`, for example `By: pshah (computer login)`. If it's `unknown`, leave it out of the folder name.

**Set up sharing.** If `.evidence/.gitignore` doesn't exist, create it as an exact copy of [templates/evidence.gitignore](templates/evidence.gitignore). Git then offers only the combined checks to the team, and the task folders stay on this computer. If the file exists, never change it: the user may have chosen to share more. If the project's own `.gitignore` already excludes `.evidence/`, leave that alone and tell the user that their checks won't be shared.

Don't commit anything unless the user asks. Shared files may become public, so keep credentials, customer data and personal details out of them. The user's name is the only exception.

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

**Tag lasting criteria with `[keep]`**, right after the number. These go into the combined checks file, which is rerun after other changes. Use it only if the criterion should stay true long after this task, whatever new data arrives:

- `1. [keep] fct_orders has one row per order_id`
- `2. fct_orders still has 1,204 rows` has no tag, because the count will change
- `3. The legacy files are unchanged` has no tag, because it only matters for this task

If you aren't sure, leave the tag off. The user can add or remove tags at any time.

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

If you write a script to run a check, save it: in `.evidence/checks/` for a `[keep]` criterion, otherwise in the task folder.

If a check fails, go back to Step 3, then run **all** the checks again.

**Add the `[keep]` checks to the combined file.** Once they pass, add each `[keep]` criterion to `.evidence/CHECKS.md`. If the file doesn't exist, create it from [templates/CHECKS.md](templates/CHECKS.md). Read the whole file first:
- **Already there?** Don't add it again, even if the wording differs.
- **Has the user changed the rule?** Update the old row. Never change or remove a row because its check failed.
- **New?** Add a row under the matching area, or start a new area.

Each row must work on someone else's computer: an exact command that runs from the repo root, with no paths or settings from this one. Say what the output must show, and avoid values that will go out of date, such as a row count.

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
| No `FAIL`, at least one `UNVERIFIED` | `DONE WITH N UNVERIFIED`, plus a `Need to check separately:` line |
| All `PASS` | `DONE` |

Use the first line that applies. **Never write `DONE` with a `FAIL` or `UNVERIFIED` row.** Worked examples are in [references/verdicts.md](references/verdicts.md).

On the `Need to check separately:` line, give each `UNVERIFIED` row as `#` and its number, then a few words on what to check: `#3 button on a phone; #5 totals in production`. A bare number looks like a count.

Then end your final message with the evidence table, the verdict line, any `Need to check separately:` or `Needs:` line, and the path to the task folder. What you say around the table must agree with the verdict.

If you edit or delete any project file after this, the evidence is stale. Go back to Step 4.

## Rerunning saved checks

When the user asks to run the saved checks, use `.evidence/CHECKS.md`:

1. Read each command and script before you run it. Skip any that would change data or files, and say so.
2. If two rows contradict each other, run both and ask the user which rule is right.
3. Create a new task folder named `<YYYYMMDD-HHMM>-<user>-rerun-checks`, with the saved checks as its criteria. `By:` is the person running them now. Continue from Step 4, but leave `CHECKS.md` as it is.

Report failures. Don't fix them unless the user asks.

## When you're stuck

Don't lower the bar and don't loop. Write the verdict `BLOCKED` with a `Needs:` line that says exactly what you need from the human, such as `Needs: read access to the ANALYTICS.RAW schema`.

## Subagents

A subagent saying "success" is a claim, not evidence. Read the diff and open the proof files yourself before you write `PASS`. If you can't, rerun the check.

## With superpowers

If the superpowers plugin is installed, keep using it. Exhibit's table is the output format for its `verification-before-completion` step, so verify once and record it here.

## Before you claim anything

If you catch yourself thinking "this is too small to check" or "it's obviously fine", read [references/red-flags.md](references/red-flags.md).
