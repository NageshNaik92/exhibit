---
name: exhibit
description: Use on any task that changes code, SQL, dbt models, pipelines or UI, before claiming it is done, fixed, passing or complete. Requires frozen acceptance criteria up front and recorded evidence (commands, exit codes, query results, screenshots) before any completion claim, and keeps the project's documents in docs/ up to date: requirements, test cases and test rounds (Excel), architecture and deployment (Word). Data changes need reconciliation evidence.
---

# Exhibit: prove it before you say it

## The rule

**No completion claim without an `EVIDENCE.md` that covers every criterion, and project documents that match the code.**

"Done", "fixed", "works", "all tests pass", "ready" and ✅ are all claims. So is any sentence that implies the work is finished. If you haven't run the check since your last edit, you don't know the answer, so don't state one.

Skip this skill only when the task changes no files and no data, such as answering a question.

Work through the six steps in order. There are two places to write to:

```
docs/              shared     the project's documents, kept for its whole life
  testing/         requirements.csv, test-cases.csv, rounds/, checks/
  architecture/    Architecture.md, images/
  deployment/      Deployment.md, images/
                   Exhibit builds Test-Cases.xlsx, Test-Report.md and the .docx files from these
.evidence/         private    working notes, which stay on this computer
  <YYYYMMDD-HHMM>-<user>-<task>/    one per task
    CRITERIA.md    written before the first edit
    EVIDENCE.md    written after the last check
    q/, shots/, logs/    queries and results, screenshots, command output
```

Both are at the repo root. To name a task folder, use local time, then who is doing the task, then a short task name, in lowercase letters, digits and hyphens only: `.evidence/20261213-0930-priya-shah-order-totals/`.

**Record who did it.** Use the first of these that gives a name:

1. The Git name, from `git config user.name`
2. The name the user has given you: they wrote it as their own name in this conversation, or it's in the name field of their profile or their saved instructions
3. Their computer login, from `whoami`, without any domain before a `\`. Skip shared logins such as `root`, `admin` or `runner`
4. `unknown`

**Never work a name out** from an email address, a file path, an account ID or a repo owner, even if it looks obvious. If you can't point to where the name was given, go to the next source. Don't stop to ask for one.

Use the name in the folder name as above, and in full on the `By:` line of `CRITERIA.md` and `EVIDENCE.md`. If it didn't come from Git, add one of these three labels, exactly as written: `(from chat)`, `(from profile)` or `(computer login)`, for example `By: pshah (computer login)`. If it's `unknown`, leave it out of the folder name.

**Find the script.** Below, `exhibit.py` means:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py"
```

If `python3` isn't available, use `python` or `py -3`. If the path doesn't exist, which is normal in agents other than Claude Code, look for `scripts/exhibit.py` two folders above this skill's folder. If it isn't there either, you can still edit the `.csv` and `.md` files, but you can't run rounds or build the Excel and Word files. Say so at the end.

**Follow the team's settings.** If the repo has `exhibit.yml` or `exhibit.json`, read it at the start of each task and follow it, as [references/config.md](references/config.md) explains. Never change it to get past a check.

**The agent instructions file.** Only when the user asks to set up or fix `AGENTS.md`, follow [references/agents-md.md](references/agents-md.md). Never write it unasked.

**Set up the project once**, without waiting to be asked:
- If `requirements.csv`, `Architecture.md` or `Deployment.md` is missing, run `exhibit.py docs init`. It creates only what's missing.
- If `.evidence/.gitignore` doesn't exist, create it as an exact copy of [templates/evidence.gitignore](templates/evidence.gitignore). If it exists, never change it: the user may have chosen to share more.
- If `.evidence/CHECKS.md` exists, it's from an older version. Move its rows into the test cases, delete it and tell the user.

Don't commit anything unless the user asks. Shared files may become public, so keep credentials, customer data and personal details out of them. The user's name is the only exception.

## Step 1: Freeze the criteria

Do this **before your first edit**. Reading code to understand the task is fine.

Create `CRITERIA.md` from [templates/CRITERIA.md](templates/CRITERIA.md). Write numbered criteria, one line each. Each one must be checkable: someone else could run a check and get a yes or no.

- Weak: `Totals are correct`
- Checkable: `SUM(item_total) in fct_orders equals SUM(amount) in stg_order_items`

Cover what the user asked for, plus what must not break.

**Data tasks** (`*.sql`, dbt models, seeds, snapshots, macros, pipelines, loads, migrations): read [references/data-checks.md](references/data-checks.md) and add its checks for each affected table, without being asked: the row count against the baseline, a unique and never-null key, keys that reconcile with the source both ways, the intended columns, and dbt tests in dbt projects.

**UI tasks** (pages, components, styles, templates): add one criterion per visible outcome. Each needs a screenshot that you open and describe, as [references/ui-checks.md](references/ui-checks.md) explains.

**Tag lasting criteria with `[keep]`**, right after the number. Each one becomes a test case, which is rerun after other changes. Use it only if the criterion should stay true long after this task, whatever new data arrives:

- `1. [keep] fct_orders has one row per order_id`
- `2. fct_orders still has 1,204 rows` has no tag, because the count will change
- `3. The legacy files are unchanged` has no tag, because it only matters for this task

If you aren't sure, leave the tag off. The user can add or remove tags at any time.

The criteria are now frozen. If one has to change, edit it and add a `Changed:` line saying what changed and why. Never change a criterion because the work failed it.

## Step 2: Capture baselines (data tasks)

Before you change anything, record the row count, distinct key count, null key count and columns of each affected table in `q/00-baseline.csv`, using the queries in [references/data-checks.md](references/data-checks.md). You can't recover "before" afterwards.

If you can't get a baseline, put the reason on the `Baselines:` line, for example `Baselines: none (new model)`. For tasks that don't touch data, write `Baselines: n/a (no data change)`.

## Step 3: Do the work

Make the change. If you discover a requirement, add a criterion and a `Changed:` line.

**Update the test documents as part of the work.** Read [references/test-workbook.md](references/test-workbook.md) the first time, then edit the two `.csv` files:
- **Requirements:** add what the user asked for, in their terms. If a requirement already covers it, reword that one instead.
- **Test cases:** add one for each `[keep]` criterion and each visible outcome, linked to its requirement. If your change makes an old one wrong, update it or set it to `Retired`. Never change or retire a test case because it failed.

**Update the architecture and deployment documents too**, if the task changes anything they describe. Read [references/project-documents.md](references/project-documents.md) the first time. Write out any `TODO` that's left from the template. Show a new or changed main screen as a screenshot, or a main command with its captured output.

## Step 4: Verify fresh

After your **last edit**, for each criterion:

1. Choose a check that would fail if the criterion were false.
2. Run it now. Results from before the last edit don't count.
3. Save the raw output in the task folder. For commands, include the exit code.
4. Read the output, then decide the result.

A passing build isn't evidence that the numbers are right. A screenshot you haven't opened isn't evidence of anything.

Checks must be read-only: never modify or delete data to verify it. Keep credentials and real customer records out of saved output. Prefer counts and keys.

If you write a script to run a check, save it: in `docs/testing/checks/` if a test case uses it, otherwise in the task folder.

**Run a test round.** Run `exhibit.py docs build`, then `exhibit.py docs round`, which runs every automated test case and records the real results. If that would take too long, run only the affected ones with `--only TC-012 TC-013` and say so. Then run `exhibit.py docs check` and fix any problem it reports.

If a check or test case fails, go back to Step 3, then run **all** the checks again.

## Step 5: Write EVIDENCE.md

Remove any temporary files your checks left behind, then run `exhibit.py fingerprint`.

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

**Keep the final message short.** Don't paste the evidence table. After saying what you changed, end with these lines, and nothing that disagrees with them:

```
VERDICT: DONE WITH 1 UNVERIFIED
Test round: 33 passed, 0 failed, 1 not run
Documents updated: Test-Cases.xlsx (REQ-009, TC-035, TC-036), Architecture.docx (Orders page)
Need to check separately: #5 Export button on a phone
```

Explain each `FAIL` in a sentence. Show the full table only if the user asks.

If you edit or delete any project file after this, the evidence is stale. Go back to Step 4.

## When the user asks for a test round

1. Run `exhibit.py docs round --dry-run` and read every command. If one would change data or files, tell the user and leave it out with `--only`.
2. Run the round. Report the totals and each failure. Don't fix failures unless the user asks.
3. Manual test cases stay `NOT RUN` until someone does them. The user can fill them in in the workbook, using any spreadsheet app, or tell you the result. [references/test-workbook.md](references/test-workbook.md) explains both.

## When Exhibit stops you

In Claude Code, Exhibit checks your message when you finish. If it says the work is done but the proof is missing or out of date, you get a message that starts with `Exhibit:`. Fix what it names. Don't reword the message to get past it.

Only the user can accept unproved work, by typing `/exhibit:accept` and a reason. Never run that command, write to `.evidence/.ledger/` or `docs/testing/accepted/`, loosen `exhibit.yml`, or press the user to accept. If they do accept, leave the verdict as it is and say what wasn't proved.

## When you're stuck

Don't lower the bar and don't loop. Write the verdict `BLOCKED` with a `Needs:` line that says exactly what you need from the human, such as `Needs: read access to the ANALYTICS.RAW schema`.

## Subagents

A subagent saying "success" is a claim, not evidence. Read the diff and open the proof files yourself before you write `PASS`. If you can't, rerun the check.

## With superpowers

If the superpowers plugin is installed, keep using it. Exhibit's table is the output format for its `verification-before-completion` step, so verify once and record it here.

## Before you claim anything

If you catch yourself thinking "this is too small to check" or "it's obviously fine", read [references/red-flags.md](references/red-flags.md).
