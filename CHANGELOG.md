# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [1.1.0] - 2027-01-02

### Security
- An "accepted" line the agent writes into the ledger no longer lets an unproved "done" past the stop gate: an acceptance counts only if it came after the agent last touched Exhibit's records, the ledger or `docs/testing/accepted/`, or wrote text naming them. The hook before edits refuses an edit to those records in every mode.
- The pre-commit hook doesn't trust a decision in `docs/testing/accepted/` if a ledger on the computer shows the agent touching Exhibit's records since it was made, unless the user's own acceptance of it came after.
- Test rounds mask secrets and the team's `mask:` patterns in their logs and in the results shared in `docs/testing/rounds/`, and so does output captured into the architecture and deployment documents.
- Checks that write to files are refused: output sent into a file with `>` or `>>`, `tee`, `sed -i`, `mv`, `Set-Content`, `Out-File`, `Move-Item` and the like, and code run with `-c` or `-e` that opens a file to write. Output sent to nothing, such as `> /dev/null`, and `>` inside a quoted argument still run. The directory edition says the same, and to mask a sign-in value before output goes into a shared file.
- A Word file in `docs/` that unpacks to more than 100 MB isn't unpacked. The session recorder, for people working on Exhibit, never copies `.env` files, private keys or key stores.
- The workflows pin each action to a commit SHA, check out without keeping the token, and Dependabot keeps the pins current.
- The evals and Playwright workflows install exact versions of their npm packages: Claude Code 2.1.358 and playwright-core 1.66.1. Dependabot doesn't update these: change them by hand.

### Added
- `directory-edition/`: Exhibit as Markdown and JSON only, with no scripts, no hooks and no gates. It changes nothing on the user's machine beyond the task's own files. A test holds the edition to the plugin directory's file rules.
- Git hooks, installed only when you say yes (`exhibit.py hooks install`, offered by `/exhibit:init`): pre-commit checks, with no tests run, that the agent's work has evidence or your decision; pre-push runs every automated test case, or else the newest task's saved checks, without changing `docs/`. A person's own commits are never stopped, a hook that isn't Exhibit's is never overwritten, and `core.hooksPath` is honoured. `exhibit.py hooks remove` takes them out.
- `documents: false` in `exhibit.yml` turns the project documents off: `start`, `init` and `verify` make and update nothing in `docs/`, no test cases are added, the stop gate doesn't check them and pre-push runs the newest task's checks. The default is unchanged. The directory edition reads the same setting.
- A check can say which files it reads, as `test [reads: src/**, package.json]:` in `CRITERIA.md`, or the team can in `exhibit.yml`'s `reuse` list, which wins. After it passes, `verify` gives its result again while none of those files, nor PATH, has changed and no command that changes files has run, so an edit to the README doesn't rerun the build. Without it, any change reruns the check, as before. The directory edition gives the same rule.
- A hook before file edits (`PreToolUse`): once per session, if no task is open, it refuses the first edit to a project file and tells the agent to start the task and write `CRITERIA.md` first, so the criteria come before the work instead of a note after it. `gate.mode: warn` makes it a note. It tries `py -3` first, since it runs before every edit. The refusal doesn't say it's given only once, which in a live run the agent read as leave to make the edit again without a task.
- `exhibit.py docs retire TC-004 "why"` retires a test case or requirement, adding why, who and when to its text, and names any test case left covering only a retired requirement.

### Fixed
- A check that failed is run again on the next verify, as documented, instead of its saved result being given again. A saved result is also not given again after PATH changes, since that can change which program a command runs.
- A check whose program isn't found fails, even when a pipe or `&` makes the shell's exit code 0, such as `'npx' is not recognized` under cmd.exe. A command with its own `||` fallback keeps its exit code.
- Checks and test rounds run with `PYTHONDONTWRITEBYTECODE=1`, so they write no `.pyc` files. `start` warns when git tracks compiled files, which running the code rewrites.
- `exhibit.py verify` and `results` no longer take a `Saved:` or `Results:` line that a check printed itself, such as from another task's verify, as the check's log or test counts. The runner hands them over directly, and keeps the line it added to each saved log in `logs/.results.json`, so a check given again or rechecked later isn't read from its own output either.
- Exhibit refuses `git branch -D`, `-d` and `--delete`. The rule was written with `-D`, but commands are matched in lowercase, so it never matched. A branch name such as `feature-d` isn't refused.
- Exhibit's git rules see past options that take a value, so `git -C repo push`, `git -C repo branch -D x` and `git -c core.pager=cat reset --hard` are refused like the plain commands.
- A plain word in a Proof cell, such as `init.md`, is no longer reported as missing proof (`MISSING_PROOF`). A path counts as cited proof if it names a folder, such as `logs/02-tests.log`, or the file is in the task folder, so a made-up `logs/` or `shots/` path is still caught.
- A log the agent cites in its result is named once in the Proof cell, not twice.
- The ledger's speed test measures CPU time, so tests running at the same time can't fail it.
- The plugin has one icon, `.claude-plugin/icon.png`, used by both editions; the copy in `assets/` is gone.
- The README's demo replay has a new panel 3, from a live run on 1 January 2027: Exhibit refuses the first edit until the criteria are written, and the agent stops and asks rather than going round it. Panels 1 and 2 are from 16 December 2026.
- The README's demo replay is redrawn at the README's width, so its text isn't scaled down and blurred, and slower, so each part can be read. Panel 2 no longer ends with a test round line, which `verify` no longer prints.

### Changed
- `shell: bash` or `shell: powershell` in `exhibit.yml` runs checks and test cases there, with the program's own exit code. On Windows, bash is the one that comes with Git, never WSL's. Without it, checks run in cmd.exe on Windows and sh elsewhere, as before, and `verify` and `baseline` warn about a check whose program path has a `/`, which cmd.exe can't start. Exhibit refuses PowerShell's `ri`, like `Remove-Item`.
- The skill says to use `py -3` on Windows, where `python3` is often missing.
- `scripts/set_version.py 1.1.0` also names and dates the changelog's Unreleased section, and starts a new one.
- A page that needs a sign-in: both editions' UI guides say to use the project's own screenshot script with a test account as the check, and to open the picture, or else mark the row `UNVERIFIED (needs sign-in)`. `exhibit.py shot` still never uses the user's sign-ins.
- `exhibit.py hook` loads nothing else before it starts, so every hook starts faster.
- Both editions' red flags name "I'll make this first edit, then start", and the directory edition stresses doing step 1 before your first edit, since it has no hook to say so.
- When a [keep] criterion's command changes, `verify` updates its test case instead of adding a second one, and says so. It does this only when there's exactly one active automated case with that title; otherwise it adds a case as before.
- The skill shows a test for a document's wording: `grep -q`, or `findstr /c:` on Windows. The directory edition says to search the file for the text.
- A check that passed shows its summary without test progress lines, dbt's progress lines or a list of 6 or more built files, and says how many lines it left out. The saved log keeps them all, and a failure is shown as it is. The lines are left out before the output is cut to its last lines, so a long build list can't hide the summary.
- `exhibit.py verify` checks the change and no longer runs the full test round, so small changes verify faster. `verify --full`, `exhibit.py docs round` or the pre-push hook run every test case.
- The criteria outline and both editions' skills ask for the tests that cover the change, not the whole suite, so a criterion doesn't run every test on each verify.

## [1.0.0] - 2026-12-22

The first stable release: the method, the stop gate, data and UI checks, project documents, team settings, the pull request check and the benchmark, measured on the cheapest model tier and on Opus.

### Added
- `/exhibit:agents`, `exhibit.py agents facts` and `exhibit.py agents check`: write or update `AGENTS.md` from the project's real commands. The command shows a draft or numbered suggestions and writes only after your yes. The check names each script, make target or path that no longer exists, a missing definition of done, a file over 150 lines and anything that looks like a secret, with its line (F13).
- `exhibit.py start`, `run`, `finish` and `docs sync`: each does in one command what took the agent several turns, so a task costs fewer tokens: on the demo, about 45 turns instead of 62. `start` makes the task folder and prints the team's rules and an outline of the criteria; `run` saves a check's output and exit code; `finish` prints the fingerprint and an outline of the evidence; `docs sync` captures, builds, runs the round and checks.
- Exhibit never runs a check, test case or captured command that would delete, drop, truncate, update, insert, force-push or fully refresh. The case is `NOT RUN`, with the reason. `exhibit.py validate` reports saved SQL that writes.
- The stop gate reports proof saved before the last edit. If the agent edits a file after writing its evidence, the ledger hook tells it once, at once.
- An eval suite for `claude plugin eval` in `evals/`.
- `exhibit.py run --report <file>` records the passed, failed and skipped counts from the JUnit XML file a test runner writes (pytest, Maven, Gradle, Jest, Go, .NET, Playwright). dbt's `target/run_results.json` is read without being asked. Only a file written during the run counts; console text is never read.
- `exhibit.py recheck` lists a task's saved checks without running anything. With `--run` it runs the safe ones again and says whether each exit code and count is the same; it never runs a command Exhibit would refuse.
- `exhibit.py run` masks private keys and AWS, GitHub, GitLab, Anthropic and Slack tokens in what it saves and shows, plus the team's own patterns from `mask:` in `exhibit.yml`. `validate` reports a proof file that holds one of those secrets (`SECRET_IN_EVIDENCE`).
- The stop gate reports a criterion changed, added or removed after the work began without a new `Changed:` line (`CRITERIA_CHANGED`). The ledger records the criteria at the first change to the project.
- `exhibit.py verify` runs every check written in `CRITERIA.md` (`test:` or `check:` under a criterion), adds test cases, updates the documents and writes the evidence, in one command. `baseline` records the table before the change and `results` takes the agent's judgments. On the demo this took 40% fewer turns and cost 41% less than the previous version, measured on the same day.
- `exhibit.py start --small`: a shorter path for a small code-only change. The stop gate refuses it when data, UI or more than three files changed.
- `exhibit.py start` names large data files so the agent queries them, and, in a project with SQL, two checks against the raw source that agents often miss.
- A loop breaker in Claude Code: the same command failing 5 times in a row with nothing changed ends the turn. `limits:` in `exhibit.yml` changes it, caps the commands and edits in one request, or warns at a number of tokens.
- `skills:` in `exhibit.yml`, or `exhibit.local.yml` for one person, names a skill to use in place of one of Exhibit's guides.
- `exhibit.py ci` and a GitHub Action in `ci/` that fail a pull request whose evidence is missing, invalid or out of date.
- A benchmark in `benchmark/` with planted faults and clean tasks, graded by a script, its results, and a formula for what Exhibit is worth. A third eval, and a workflow that runs the evals on three models.
- `/exhibit:report` and `/exhibit:pr` list each limit reached since the task began: a loop stopped, a cap reached or a token budget passed. Before, only the agent and the hidden log knew.
- The loop breaker also warns, once, when the agent changes a file back to an earlier version twice in one request. Nothing is stopped: going back can be right.
- Recorded sessions in `tests/fixtures/sessions/` are played through the real hook command on every test run, so a change to what Exhibit tells the agent shows up at no cost. A fourth eval checks that an agent stuck on a missing key reports `BLOCKED` with a `Needs:` line, instead of faking the key or retrying.
- At the first edit in a session, if no task is open, the ledger hook tells the agent once to write criteria before its next edit. Agents often edit first and found the method only when the gate sent them back.
- `EXHIBIT_RECORD` records a live session's hook calls, answers and changed files, masked, and `tests/record_replay.py` turns the recording into a replay test, only if every replayed answer matches the live one.
- Three benchmark tasks held out from tuning (`duplicate-lines`, `missing-discounts`, `mixed-dates`), and `benchmark/run.py --held-out` to run only them.
- The Evals workflow runs each case 3 times and fails when a case scores below 2 of 3.
- In a dbt project, `exhibit.py start` lists the models downstream of a model named in the task title, from dbt's own `target/manifest.json`, so the criteria can cover what must not break.
- Faster rounds and checks. A round and `exhibit.py verify` run 4 test commands at once (`rounds.parallel`); one that fails is run again on its own, and that result counts. Tests run before the queries that read what they built, and database commands run one at a time.
- A check or round command is not run again when nothing has changed since it passed: every project file is byte-for-byte the same and no ledger shows an edit or a file-changing command since. The saved result is shown, with its file. Without a ledger, after any change, for a database command or with `--again`, it always runs. A failure always runs again.

### Changed
- No model is fixed anywhere. The benchmark runs the cheapest tier by its alias, which Claude Code maps to each provider's own model, or `EXHIBIT_MODEL`; the Evals workflow runs the models chosen when it starts, the cheapest tier by default. Exhibit itself calls no model: the skill runs on whatever the agent uses.
- The tool call cap reads a running count kept beside the ledger, under a lock, instead of reading the whole ledger after every command and edit.
- The Word and Excel files and `Test-Report.md` are built, not kept in Git. `docs/.gitignore` leaves them out, `exhibit.py docs build` makes them, and a release workflow attaches them to each GitHub release. A missing or old one is a note, so the stop gate no longer sends the agent back for it; entries a person typed into the workbook still must be read in first.
- Test rounds are saved in `docs/testing/rounds/<person>/`, and each person's newest 5 are kept, plus any older round that still holds a test case's latest result, so no result is lost. `rounds.keep` in `exhibit.yml` changes the number; 0 keeps them all. Rounds in the old flat folder are still read.
- The five pages in `docs/` (how it works, questions, compatibility, superpowers, release notes) are one page, `docs/guide.md`. The demo picture is in `assets/`.
- `limits.tool_calls` defaults to 400, from 0 (no limit). The busiest real request measured on local sessions used 294.
- The Evals workflow's default spending limit is $6 a model, from $3, so 3 runs of each case can finish.
- The read-only filter also refuses SQL in single quotes, SQL files that write, `find -delete`, `DELETE` requests, `git checkout .`, `git stash`, `gh` and cloud deletes, and `shutil.rmtree`.
- The ledger masks secrets too. Masking now covers Stripe and Google keys, passwords in URLs and settings such as `PGPASSWORD=`, and bearer tokens.
- The skill is half the size (86 lines, from 195), and its description, which is in every session, is 258 characters, from 455. The detail is in the guides and in what the commands print.
- `docs round` prints the totals and what didn't pass; `--verbose` lists every case.
- A section left from the template in `Architecture.md` or `Deployment.md` is a note, not a problem, so a small change no longer makes the agent write both documents in full. `/exhibit:init` offers to write them.
- `agents facts` leaves out script names that read like instructions to an agent.

### Fixed
- The `fix-a-bug` eval's project had no `tests/__init__.py`, so a plain `python -m unittest` found no tests.
- The loop breaker's own tests could never fail: a helper named `fail` took the place of the one every failed assertion calls. A test now keeps any helper from hiding one of unittest's.
- A `Changed:` line between two criteria hid every criterion after it, so the gate could pass work with unproved criteria.
- Editing a file Git ignores no longer counts as work or as the last edit. The fingerprint already left such files out, but the stop gate treated the edit as new, so every check from before it stopped counting.
- Two test rounds in the same minute: the second is now the latest, so a passing rerun no longer shows the first one's failures.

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
