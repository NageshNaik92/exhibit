# Evidence format

`CRITERIA.md` and `EVIDENCE.md` are read by a script as well as by people, so follow the format exactly.

## CRITERIA.md

```markdown
# Criteria — Add item total to fct_orders
Created: 2026-12-13T09:30:00+11:00
Request: Add total item value to fct_orders

1. fct_orders has one row per order_id
2. fct_orders row count matches the baseline

Baselines: q/00-baseline.csv
Changed: #2 added; the request implies no orders are lost
```

- Criteria are single lines in the form `1. <text>`, between the `Request:` line and the `Baselines:` line. Leave a blank line before and after the list.
- Don't renumber. A new criterion takes the next free number.
- `Changed:` appears only if the criteria changed. Use one line per change.

## EVIDENCE.md

The header lines, then exactly one table, then the verdict.

| Part | Rule |
|---|---|
| `Fingerprint:` | 12 or more hex characters from `exhibit.py fingerprint`, or `UNAVAILABLE` |
| `Completed:` | ISO-8601 timestamp |
| Table header | `#`, `Criterion`, `Check`, `Result`, `Proof`, in that order |
| `#` | The criterion's number. Every criterion has a row |
| `Check` | The exact command you ran, in backticks, or a short description such as `screenshot` |
| `Result` | `PASS`, `FAIL` or `UNVERIFIED (<reason>)`. The reason can't be empty |
| `Proof` | What the output shows, then the proof file. Use `—` if there is none |
| `VERDICT:` | Required. See [verdicts.md](verdicts.md) |
| `Check by hand:` | Required if any row is `UNVERIFIED`. List those numbers: `2, 5` |
| `Needs:` | Required if the verdict is `BLOCKED` |

**Proof files**
- Paths are relative to the task folder, such as `q/01-keys.csv`, with no spaces.
- Use one of these extensions: `csv`, `txt`, `log`, `png`, `jpg`, `json`, `sql`, `md`.
- Every path in a Proof cell must exist in the task folder. Don't mention source files there, because they will be read as missing proof.

**Pipes:** a `|` inside a cell splits it. Write it as `\|`.

## Saving output with its exit code

Don't pipe a check into `tail` or `tee`: you get the exit code of the last command in the pipe, not of the check.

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

| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | Orders page shows an Export button | `npx playwright screenshot http://localhost:3000/orders shots/01-export.png` | PASS | Export button visible top right · shots/01-export.png |
| 2 | Existing tests pass | `npm test` | PASS | exit code 0, 48 passed · logs/02-tests.log |
| 3 | Button is usable on a phone | screenshot | UNVERIFIED (no mobile viewport available) | — |

VERDICT: DONE WITH 1 UNVERIFIED
Check by hand: 3
```
