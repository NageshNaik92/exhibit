# Evidence format

`CRITERIA.md` and `EVIDENCE.md` are read by a script as well as by people, so follow the format exactly. `exhibit.py verify` and `exhibit.py results` write `EVIDENCE.md` for you: the rest of this guide is for writing it by hand.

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
- Under a criterion, an indented `test: <command>` proves it by its exit code, and `check: <command>` shows something to read. `[baseline]` after either word runs it before the first edit too. `[reads: src/**, package.json]` says which files it reads: after it passes, `exhibit.py verify` gives its result again while none of them, nor PATH, changes and no command that changes files runs. `*` matches within a folder, `**` across folders. Name every file it reads, tests and config included, or leave it out. `exhibit.py verify` runs them all. They can change without a `Changed:` line.
- `Size: small`, after `By:`, marks a small change to code only. The stop gate reports it if the change grew.
- `[keep]` is optional. It goes straight after the number, in lowercase, and marks a criterion that should stay true after this task. It becomes a test case: see [test-workbook.md](test-workbook.md). Adding or removing it doesn't need a `Changed:` line.
- The tag belongs only in `CRITERIA.md`. Leave it out of the evidence table.
- Don't renumber. A new criterion takes the next free number.
- `Changed:` appears only if the criteria changed. Use one line per change.

## EVIDENCE.md

The header lines, then exactly one table, then the verdict.

| Part | Rule |
|---|---|
| `Fingerprint:` | 12 or more hex characters from `exhibit.py finish` or `exhibit.py fingerprint`, or `UNAVAILABLE` |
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
- If a test round proved the criterion, name the round and the test case instead: `PASS in round 20261213-1010-priya-shah, TC-012`.

**Pipes:** a `|` inside a cell splits it. Write it as `\|`.

## Saving output with its exit code

Use `exhibit.py run <name> -- <command>`. It saves the output and the exit code as `logs/NN-<name>.log` in the latest task folder, and shows you the end of it. If you can't use it, redirect the output yourself. Don't pipe a check into `tail` or `tee`: you get the exit code of the last command in the pipe, not of the check.

Bash:
```bash
pytest -q > "$TASK/logs/01-tests.log" 2>&1; echo "exit code: $?" >> "$TASK/logs/01-tests.log"
```

PowerShell:
```powershell
pytest -q *> "$TASK/logs/01-tests.log"; "exit code: $LASTEXITCODE" >> "$TASK/logs/01-tests.log"
```

Here `TASK` is the path to your task folder. Open the log afterwards and read it.

## Example 1: data

```markdown
# EXHIBIT — Add item total to fct_orders
Fingerprint: 3f9a1c0b7e42
Completed: 2026-12-13T10:05:00+11:00
By: Priya Shah

| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | One row per order_id | `duckdb dev.duckdb -csv -f q/01-keys.sql` | PASS | 1204 rows = 1204 distinct keys · q/01-keys.csv |
| 2 | Row count matches the baseline | `duckdb dev.duckdb -csv -f q/02-count.sql` | PASS | 1204 before, 1204 after · q/00-baseline.csv, q/02-count.csv |
| 3 | dbt build passes for fct_orders | `dbt build --select fct_orders` | PASS | exit code 0, 0 errors · logs/03-dbt-build.log |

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
| 1 | Orders page shows an Export button | `npx playwright screenshot http://localhost:3000/orders shots/01-export.png` | PASS | Export button visible top right · shots/01-export.png |
| 2 | Existing tests pass | `npm test` | PASS | exit code 0, 48 passed · logs/02-tests.log |
| 3 | Button is usable on a phone | screenshot | UNVERIFIED (no mobile viewport available) | — |

VERDICT: DONE WITH 1 UNVERIFIED
Need to check separately: #3 button on a phone
```
