# The evidence check: is EVIDENCE.md complete and consistent?

**The command** `check [task folder]` checks a task folder (the newest if none is given), prints each problem as `<CODE>: <message>`, and exits 1 if there are any, else prints `No problems found` and exits 0. The [stop gate](stop-gate.md) uses the same checks. In CI, it can also compare the evidence's fingerprint with the files' (`STALE_FINGERPRINT`).

## Reading EVIDENCE.md

Read as UTF-8 (skip a byte order mark). A **field** is a line `Name: value`, any case, optionally in `**bold**`; its value has `*`, backticks and spaces trimmed from both ends.

- The **table** starts at a row whose cells, trimmed of `*`, backticks and spaces and in lowercase, are exactly `#`, `criterion`, `check`, `result`, `proof`. It ends at the first line without `|`. Count how many tables there are. Skip separator rows (cells of `-` with optional `:` at either end).
- **Cells:** trim the line, drop one `|` at each end (not an escaped `\|`), split at `|` not after `\`, trim each cell, and turn `\|` into `|`.
- **A row** needs 5 cells and a first cell of digits, optionally after `#`. Anything else is a malformed row.
- **Result:** `PASS`, `FAIL` or `UNVERIFIED` in any case; or `UNVERIFIED (<reason>)`. Anything else is kept as written, and is a problem.
- **Proof files:** in the Proof cell, remove URLs (`URL`), turn `\` into `/`, and find each path ending in one of the allowed extensions (`PROOF_PATH`), once each. Keep only those that hold a `/` or are a file in the task folder: a bare word such as `init.md` is text, not a citation.
- **Fields** outside the table: `Fingerprint`, `VERDICT` (value in capitals, a trailing full stop removed, spaces made single), `Needs`, `Need to check separately` (the numbers after each `#`).

```text
PROOF_PATH (IGNORECASE):  [\w./-]+\.(?:csv|txt|log|png|jpg|json|sql|md)(?!\w)
URL:  \w+://\S+
```

## Reading CRITERIA.md

If the file has a `Request:` field, criteria start after it; otherwise from the top. A criterion is a line `<number>. <text>`. A leading `[keep]` (any case, any spaces inside) is taken off the text and marks it kept. A `Changed:` field is counted, and so is the end of the list once there are criteria: after that, only the next number in order is a criterion. A `Baselines:` field ends the list the same way. The same number twice keeps the last text.

## Problems, in this order

| Code | When | Message |
|---|---|---|
| `NO_TABLE` | More than one table | `EVIDENCE.md has <n> evidence tables. Combine them into one.` |
| `NO_TABLE` | No rows and no malformed rows | `EVIDENCE.md has no valid table. Use the template in skills/exhibit/templates/EVIDENCE.md.` |
| `NO_VERDICT` | No `VERDICT:` | `EVIDENCE.md has no verdict. Add a VERDICT: line worked out from the table.` |
| `BAD_RESULT` | Each malformed row | `this row can't be read: <line>. It needs a number and five cells. Write \| inside a cell as \\|.` |
| `BAD_RESULT` | A result that isn't allowed | `row #N has the result "<result>". Use PASS, FAIL or UNVERIFIED (<reason>).` |
| `UNVERIFIED_NO_REASON` | `UNVERIFIED` with no reason | `row #N is UNVERIFIED without a reason. Say why it couldn't be checked.` |
| `UNCOVERED_CRITERIA` | No `CRITERIA.md`, or no criteria | `CRITERIA.md is missing or has no numbered criteria. Write one on each line, such as: 1. The total is right` |
| `UNCOVERED_CRITERIA` | Criteria with no row | `criteria #2, #5 have no evidence rows. Add rows or mark them UNVERIFIED with a reason.` |
| `MISSING_PROOF` | A proof file that isn't a file inside the task folder | `row #N cites <path>, which doesn't exist in the task folder. Re-run the check and save its output.` |
| `VERDICT_MISMATCH` | Below | Below |
| `WRITES_DATA` | A `.sql` file in the task folder [writes data](check-runner.md#sql-that-writes) | `<path> <why>. Checks must only read: change it to a query that reads, and don't run the old one.` |
| `SECRET_IN_EVIDENCE` | A file in the task folder holds a [secret](check-runner.md#masking) (skip images, PDFs, Office files, archives and files over 20 MB) | `<path> holds <kind>. Remove it from the file, and tell the user it may need replacing.` |

**The verdict.** `BLOCKED` needs a `Needs:` line: `the verdict is BLOCKED but there is no Needs: line. Say what you need from the human.` Otherwise the rows give it: any `FAIL` is `NOT DONE`; else N `UNVERIFIED` rows give `DONE WITH N UNVERIFIED`; else `DONE`. If there are rows and the verdict differs: when it says `DONE`, `verdict says DONE but row #N is <FAIL or UNVERIFIED>. Fix the issue or change the verdict.` (the first such row); otherwise `verdict says "<verdict>" but the rows give "<expected>". Change the verdict.`

## Conformance

### Verdict cases

| Results | Verdict |
|---|---|
| PASS | DONE |
| PASS, PASS, PASS | DONE |
| PASS, UNVERIFIED | DONE WITH 1 UNVERIFIED |
| UNVERIFIED, PASS, UNVERIFIED | DONE WITH 2 UNVERIFIED |
| PASS, FAIL | NOT DONE |
| FAIL, UNVERIFIED | NOT DONE |

### Behaviour cases

| Given | Then |
|---|---|
| Complete evidence, every criterion covered, proof files present | `No problems found`, exit 0 |
| `VERDICT: DONE` with an `UNVERIFIED` row | `VERDICT_MISMATCH`, exit 1 |
| `UNVERIFIED` with no reason | `UNVERIFIED_NO_REASON` |
| A row with 4 cells | `BAD_RESULT` |
| Result `PASSED` | `BAD_RESULT` |
| Criterion #3 with no row | `UNCOVERED_CRITERIA` |
| Proof `logs/02-tests.log` that doesn't exist | `MISSING_PROOF` |
| Proof `../../secret.txt` | `MISSING_PROOF`: outside the task folder |
| Proof `as init.md says · logs/01-x.log`, with only the log in the task folder | No problem: `init.md` is text |
| `q/01.sql` holds a `DELETE FROM` | `WRITES_DATA` |
| A log holds a private key | `SECRET_IN_EVIDENCE` |
| `BLOCKED` without `Needs:` | `VERDICT_MISMATCH` |
