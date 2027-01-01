# Test workbook

`docs/testing/` holds the project's requirements, test cases and test rounds. The text files are the source of truth. Exhibit builds the workbook and the Markdown report from them, because Git can't merge Excel files.

| File | What it is | Who changes it |
|---|---|---|
| `requirements.csv` | One row per requirement | You, or people through the workbook |
| `test-cases.csv` | One row per test case | You, or people through the workbook |
| `rounds/<person>/<round>.json` | One file per test round. Each person's newest 5 are kept (`rounds.keep`), and any older one that holds a case's latest result | Only `exhibit.py` |
| `checks/` | Scripts and queries that test cases need | You |
| `accepted/` | Each time the user accepted work that wasn't proved | Only Exhibit, when the user types `/exhibit:accept` |
| `Test-Cases.xlsx` | Everything, for people to read and fill in. Built, not kept in Git | People. You rebuild it |
| `Test-Report.md` | The same information, readable anywhere. Built, not kept in Git | Only `exhibit.py` |

## Rows

```csv
ID,Requirement,Source,Status,Added by,Added on
REQ-001,"Each order appears once in fct_orders, with its total",User request,Active,Priya Shah,2026-12-13
```

```csv
ID,Requirements,Area,Test case,Type,Steps or command,Expected result,Status,Added by,Added on
TC-001,REQ-001,fct_orders,One row per order_id,Automated,python docs/testing/checks/orders_keys.py,"exit code 0, 0 duplicates",Active,Priya Shah,2026-12-13
TC-002,REQ-001,Orders page,The total shows on a phone,Manual,1. Open /orders on a phone. 2. Open any order.,The total is visible without scrolling sideways,Active,Priya Shah,2026-12-13
```

- Put a value in double quotes if it contains a comma, a quote or a line break. Write a quote inside it as `""`.
- Add new rows at the end, with the next free number. Never reuse an ID.
- `Requirements` can list several IDs: `REQ-001, REQ-004`. Every active requirement needs at least one active test case.
- `Type` is `Automated` or `Manual`. `Status` is `Active` or `Retired`. Retire rows instead of deleting them, so that old rounds still make sense: `exhibit.py docs retire TC-004 "replaced by TC-009"`.
- `Added by` follows the same rules as the `By:` line. Use `YYYY-MM-DD` for dates.
- Describe the rule, not today's number: `0 duplicates`, not `1,204 rows`.
- Git shares these files, so leave out credentials, customer data and personal details other than names.

## Commands in automated test cases

- The command runs from the repo root and must exit with 0 only if the test passes. If a tool prints a result but always exits with 0, such as a SQL query, write a small script in `checks/` that compares it and sets the exit code.
- It must work on Windows, macOS and Linux, on someone else's computer. Use `python`, not `python3` or `py`: Exhibit replaces it with a Python that works.
- It must not change data or files.
- The last lines of its output go into the workbook, so they mustn't contain anything private.

## The commands

| Command | What it does |
|---|---|
| `exhibit.py docs sync` | After a change, in one step: captures the documents' commands, rebuilds, runs a round and checks. It prints only the totals, what didn't pass and what changed |
| `exhibit.py docs init` | Creates whatever is missing, including the [architecture and deployment documents](project-documents.md). Safe to repeat |
| `exhibit.py docs build` | Reads changes people made in the workbook, then rebuilds it |
| `exhibit.py docs round` | Runs the automated test cases and records a round. Options: `--only TC-001 TC-002`, `--app-version 1.4.0`, `--note "before release"`, `--by "Priya Shah"`, `--verbose` to list every case |
| `exhibit.py docs result TC-002 pass --actual "Total visible on an iPhone 15"` | Records a manual result |
| `exhibit.py docs retire TC-004 "the export moved to the new page"` | Sets a test case or requirement to `Retired`, and adds why, who and when to its text. When a [keep] criterion's command changes, `verify` updates its test case itself |
| `exhibit.py docs check` | Lists problems, such as a requirement without a test case or a workbook that's out of date |

If Git gives no name, pass `--by` with the name you're using on the `By:` line.

Exhibit never runs a test command that would change or delete data, such as `rm`, `DELETE FROM`, `git push` or `--full-refresh`. That case is `NOT RUN`, with the reason, and the user can run it by hand.

**In a dbt project**, make a lasting data criterion a dbt test where dbt has one: `unique` and `not_null` on the key, or `relationships` to the source, in the model's `schema.yml`. Its test case is then `dbt test --select <model>`, and every `dbt build` checks it again. To run one test, select it by name, such as `dbt test --select not_null_fct_orders_order_id`; dbt has no `column:` selector.

## Manual results

A manual test case is `NOT RUN` until somebody does it. There are two ways to record the result:

- **In a spreadsheet app:** the person fills in the yellow cells on the **Round results** sheet, then saves and closes the file. It can be Excel, LibreOffice, Numbers or Google Sheets, as long as the file stays `.xlsx` and goes back to the same place. Then run `exhibit.py docs build`.
- **Without one:** they read `Test-Report.md` and tell you what happened. Record it with `docs result`, and `--by` their name.

If you do a manual test yourself, for example with a browser tool, open the screenshot first and use `--by "<your agent name> for <user>"`. Never record a result for something that nobody looked at.

## When it stops

| Message | What to do |
|---|---|
| The same value was changed in the workbook and the text files | Show the user both values and ask which is right. Change one to match, then rebuild |
| A result was recorded by a command, so it can't be edited | Put the old value back in the workbook. Fix the cause and run a new round |
| The workbook can't be written | It's open in another program. Ask the user to close it, then run `docs build` |
| The workbook has lost its hidden sheet | Some apps drop it when they save. Rename that copy, rebuild, then record its changes with `docs result` or in the text files |
| A person filled in `Test-Cases.xlsx` | It isn't in Git, so run `docs build` on their computer first: that reads their entries into the text files |
| An ID is used twice after a merge | Give the newer row the ID in the message, and update any rows that point to it |
