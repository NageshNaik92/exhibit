# Evidence format

`CRITERIA.md` and `EVIDENCE.md` are read by people and by tools, so follow the format exactly.

## CRITERIA.md

```markdown
# Criteria — Add item total to fct_orders
Created: 2026-12-13T09:30:00+11:00
By: Priya Shah
Request: Add total item value to fct_orders

1. [keep] fct_orders has one row per order_id
2. fct_orders row count matches the baseline

Baselines: q/00-baseline.csv
Changed: #2 added; the request implies no orders are lost
```

- `By:` is the user's name. Take it from Git first, then from what the user has told you, then from the computer login, then `unknown`. If it isn't from Git, add the source as `(from chat)`, `(from profile)` or `(computer login)`, for example `pshah (computer login)`. No other label is allowed. Never work a name out from an email address, file path or account ID. `CRITERIA.md` and `EVIDENCE.md` both have this line.
- Criteria are single lines in the form `1. <text>`, between the `Request:` line and the `Baselines:` line. Leave a blank line before and after the list.
- Under a criterion, an indented `test: <command>` proves it by its exit code, and `check: <command>` shows something to read. `[baseline]` after either word runs it before the first edit too. `[reads: src/**, package.json]` says which files it reads, so that it need not run again while none of them changes: `*` within a folder, `**` across folders. Name every file it reads, tests and config included, or leave it out. They can change without a `Changed:` line.
- A criterion about a document's wording can have a `test:` too: a search of that file for the exact text, which fails when the text is missing.
- `Size: small`, after `By:`, marks a small change to code only.
- `[keep]` is optional. It goes straight after the number, in lowercase, and marks a criterion that should stay true after this task. Adding or removing it doesn't need a `Changed:` line.
- The tag belongs only in `CRITERIA.md`. Leave it out of the evidence table.
- Don't renumber. A new criterion takes the next free number.
- `Changed:` appears only if the criteria changed. Use one line per change.

## EVIDENCE.md

The header lines, then exactly one table, then the verdict.

| Part | Rule |
|---|---|
| `Fingerprint:` | `UNAVAILABLE`: this edition can't compute one |
| `Completed:` | ISO-8601 timestamp |
| `By:` | The person the work was done for. Same rules as in `CRITERIA.md` |
| Table header | `#`, `Criterion`, `Check`, `Result`, `Proof`, in that order |
| `#` | The criterion's number. Every criterion has a row |
| `Check` | The exact command you ran, in backticks, or a short description such as `screenshot` |
| `Result` | `PASS`, `FAIL` or `UNVERIFIED (<reason>)`. The reason can't be empty |
| `Proof` | What the output shows, then the proof file. Use `—` if there is none |
| `VERDICT:` | Required. See [verdicts.md](verdicts.md) |
| `Need to check separately:` | Required if any row is `UNVERIFIED`. List each as `#number` and a few words, separated by semicolons: `#2 tile total; #5 phone layout` |
| `Needs:` | Required if the verdict is `BLOCKED` |

**Proof files**
- Paths are relative to the task folder, such as `q/01-keys.csv`, with no spaces.
- Use one of these extensions: `csv`, `txt`, `log`, `png`, `jpg`, `json`, `sql`, `md`.
- Every path in a Proof cell that names a folder, such as `logs/02-tests.log`, must exist in the task folder. A bare name like `init.md` counts only if that file is in the task folder, so mentioning a source file is fine, but save proof in a subfolder.

**Pipes:** a `|` inside a cell splits it. Write it as `\|`.

## Saving output with its exit code

Save each check's output to `logs/NN-<name>.log` in the latest task folder: the command on the first line, then everything it printed, then a last line `exit code: <n>`. Take the exit code of the check itself, never of a command after it in a pipe. Open the log afterwards and read it.

- Write each check in the form your command tool accepts, and try it once before the edit. On Windows, a program path written with `/` may not start.
- If the output says a program the check runs wasn't found, the row is `FAIL`, or `UNVERIFIED` if that tool isn't available here, whatever the exit code.
- A failed check runs again after the fix. Never give its old result.
- A check that passed may be given again instead of run only when it says which files it reads, in `exhibit.yml`'s `reuse` list or as `[reads: src/**]` after `test` or `check`, and since it ran you changed none of those files and ran nothing that changes files. Say so in the row, `Given again: nothing it reads changed`, and cite its earlier log. Otherwise run it again.
- When a check passed, read the end of its log for the summary, such as the test counts, and quote that, not the progress dots or lists of built files. When it failed, read every failure.
- If git tracks compiled files, such as `.pyc` or `.class` files, tell the user once: running the code rewrites them, so they show as changed.

## Example 1: data

```markdown
# EXHIBIT — Add item total to fct_orders
Fingerprint: 3f9a1c0b7e42
Completed: 2026-12-13T10:05:00+11:00
By: Priya Shah

| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | One row per order_id | `<the project's query tool> q/01-keys.sql` | PASS | 1204 rows = 1204 distinct keys · q/01-keys.csv |
| 2 | Row count matches the baseline | `<the project's query tool> q/02-count.sql` | PASS | 1204 before, 1204 after · q/00-baseline.csv, q/02-count.csv |
| 3 | dbt build passes for fct_orders | `<dbt build for fct_orders>` | PASS | exit code 0, 0 errors · logs/03-dbt-build.log |

VERDICT: DONE
```

## Example 2: UI

```markdown
# EXHIBIT — Add Export button to the orders page
Fingerprint: b81d55e09c3a
Completed: 2026-12-13T14:20:00+11:00
By: Sam Lee

| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | Orders page shows an Export button | screenshot of http://localhost:3000/orders | PASS | Export button visible top right · the screenshot in shots/ |
| 2 | Existing tests pass | `<the project's test command>` | PASS | exit code 0, 48 passed · logs/02-tests.log |
| 3 | Button is usable on a phone | screenshot | UNVERIFIED (no mobile viewport available) | — |

VERDICT: DONE WITH 1 UNVERIFIED
Need to check separately: #3 button on a phone
```
