# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]

### Added
- `/exhibit:agents`, `exhibit.py agents facts` and `exhibit.py agents check`: write or update `AGENTS.md` from the project's real commands. The command shows a draft or numbered suggestions and writes only after your yes. The check names each script, make target or path that no longer exists, a missing definition of done, a file over 150 lines and anything that looks like a secret, with its line (F13).

## [0.4.0]

### Added
- Guides: how Exhibit works, questions and answers, Exhibit with superpowers or on its own (with what was seen in real runs), and release notes. `CONTRIBUTING.md` and `SECURITY.md` (F10).

### Changed
- The README shows the demo, says what problem Exhibit solves, lists every data check, gives a short `exhibit.yml` example, explains how it works with a diagram, and adds questions, a roadmap and how to contribute.

## [0.3.1]

### Added
- A demo project in `examples/duckdb-orders`: a dbt project on DuckDB with made-up orders, items, payments and customers, including the gaps real data has. `scripts/start.py` sets it up in a folder of its own on Windows, macOS or Linux, `scripts/reset.py` starts it again, and `DEMO.md` gives the prompts and what to expect (F09).

## [0.3.0]

### Added
- Team settings in `exhibit.yml`, or `exhibit.json`: each table's key and reconciliation source, how strict the data checks are, rules that must always hold, the app's address, the test and build commands, the evidence folder, and the stop gate's mode (`block` or `warn`) and limit. The agent follows them in every agent, and the gate in Claude Code (F08).
- `/exhibit:init`, `exhibit.py init`: sets up a project with `exhibit.yml`, `.gitignore` lines and the documents, and shows the lines that offer Exhibit to teammates. Safe to repeat.
- `/exhibit:report` and `/exhibit:pr`: the latest evidence, and Markdown for a pull request. Adding it to a pull request needs your yes.
- `exhibit.py config`: checks the settings file and names the line of any problem.

### Changed
- A settings file with a problem is ignored, and you're told why once. If the agent changes the settings during a session, the stop gate keeps its default rules until the next one.

## [0.2.0]

### Added
- Data checks: for a change to SQL, dbt models, pipelines or loads, the agent records a baseline, then checks the row count, that the key is unique and never null, that keys match the source both ways, the columns, new nulls and dbt tests. Queries are read-only and saved with their results (F06).
- SQL guides for BigQuery, Databricks, DuckDB, MySQL and MariaDB, Oracle, Postgres, Redshift, Snowflake and SQL Server, and a guide to running queries with dbt, the Snowflake CLI, SnowSQL, `duckdb`, `psql`, `bq`, `sqlite3`, `sqlcmd`, `mysql`, `mariadb`, `sqlplus`, `dbsqlcli` or a database tool. The standard queries also work on Oracle, and on MySQL before 8.0.31 through its guide.

### Changed
- The stop gate also checks that database commands cited in the evidence really ran: `bq`, `sqlite3`, `sqlcmd`, `mysql`, `mariadb`, `sqlplus` and `dbsqlcli`. It recognises a tool given with its full path or `.exe` too.

## [0.1.5]


### Added
- Stop gate: in Claude Code, the agent can't finish with "done" if it changed project files and the evidence is missing, incomplete or out of date, cites a command that didn't run, or says `NOT DONE`. Out-of-date project documents stop it too. It's told what's missing, and let go after three tries (F05).
- `/exhibit:accept <why>`: lets you accept the work anyway. Only you can run it, and it lasts until a project file changes. Who, when, why and what wasn't proved are recorded in `docs/testing/accepted/`, and shown in the test report, the workbook and `exhibit.py report`.

### Changed
- All hooks now go through one command, `exhibit.py hook`, which replaces `exhibit.py ledger` and the launcher files.
- The README has examples to try, a privacy section and help with common problems. The plugin has an icon.

### Fixed
- Criteria written below the `Baselines:` line are now read.

## [0.1.4]

### Added
- Ledger: in Claude Code, a hook records every command the agent runs and every file it edits, in `.evidence/.ledger/`. The agent doesn't write it, so it can be compared with what the agent says. Nothing is blocked yet (F04).
- The ledger stays on your computer and out of Git. Command output is stored only as a hash.


## [0.1.3]

### Added
- Architecture and deployment documents in `docs/`, built as Word files from Markdown, with diagrams, screenshots with captions, and real command output. The agent writes them and keeps them up to date. No Word needed (F12).
- `exhibit.py docs capture`: runs the commands shown in the documents and fills in their real output. Output edited by hand is reported.
- Word files changed by hand are never overwritten without being told to.
- UI checks: one screenshot per visible outcome, which the agent opens and describes (F07).
- `exhibit.py shot`: takes screenshots with an installed Chrome, Edge or Chromium. It can click, wait, and show a page as a phone does. For projects with Playwright there's also `shot.mjs`.
- Test workbook in `docs/testing/`: requirements, test cases, every test round and a coverage summary. It's built from text files that Git can merge, and the agent keeps it up to date as part of each task (F11).
- People can fill in results and edit rows in the workbook with any app that saves `.xlsx`. Exhibit reads their changes back, and stops if the same value was also changed in the text files.
- `Test-Report.md`, the same information as Markdown, and `exhibit.py docs result` to record a manual result. Neither needs a spreadsheet app.
- `exhibit.py docs init`, `build`, `round` and `check`.
- `exhibit.py fingerprint`: identifies the exact state of the code, so evidence can be checked against it later. Evidence written with the plugin now records a real fingerprint instead of `UNAVAILABLE` (F03).
- `exhibit.py validate`: checks a task's evidence for missing rows, missing proof files, and verdicts that don't match the rows (F03).
- `exhibit.py report`: shows the latest evidence and whether the code has changed since. `--pr` prints a version to paste into a pull request (F03).

### Changed
- The agent ends with a few lines instead of the whole evidence table. Ask for the table if you want it.
- `.evidence/` is now private by default.

### Removed
- `.evidence/CHECKS.md`. Its checks are now test cases in the workbook, and the agent moves existing ones across.

## [0.1.2]

### Added
- `[keep]` tag for criteria that should stay true after the task.
- `.evidence/CHECKS.md`, one combined file of every `[keep]` criterion and how to check it, so that anyone can rerun them.
- `.evidence/.gitignore`, created by the skill: only the combined checks are shared through Git. Task folders stay private unless you choose to share them.
- Each task records who did it, using their Git name (or else the name they gave the agent, or their computer login), in the folder name and on a `By:` line.

### Changed
- `Check by hand: 9` is now `Need to check separately: #9 <what to check>`, because a bare number looked like a count.


## [0.1.1]

### Added
- `exhibit` skill: the method, criteria and evidence templates, and references for the evidence format, verdicts and red flags (F02).
- Packaging for Cursor, Codex and GitHub Copilot CLI, and install steps for other agents.

### Changed
- One command, `scripts/set_version.py`, sets the same version for every agent's plugin.

## [0.1.0]

### Added
- Plugin scaffold: plugin and marketplace manifests, stub CLI, smoke tests, CI, and PR and issue templates (F01).
