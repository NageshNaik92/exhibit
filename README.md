# Exhibit

> **Exhibit A: proof your agent actually did it.**

[![CI](https://github.com/nageshnaik92/exhibit/actions/workflows/ci.yml/badge.svg)](https://github.com/nageshnaik92/exhibit/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fnageshnaik92%2Fexhibit%2Fmaster%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version)](CHANGELOG.md)

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

![The demo: without Exhibit the agent says done; with Exhibit its checks find 1,388.00 left out of a new total; before the first edit, Exhibit asks for the criteria](assets/demo_replay.gif)

*A replay of the [demo project](examples/duckdb-orders/DEMO.md), drawn from the text of recorded runs with Claude Opus 5.5 (panels 1 and 2 on 16 December 2026, panel 3 on 1 January 2027).*

**The problem.** Coding agents say "done" when the build is green. For data work, a green build proves little: a model can build, pass its tests and still drop rows, duplicate keys or leave money out of a total. In the demo, the agent's join was right and `dbt build` passed, yet the new total left out 1,388.00, and the agent didn't mention it. Exhibit makes the agent check the numbers, save the proof and give a verdict that follows from it. In Claude Code, it also stops the agent from saying "done" without that proof.

**What it does.** The `exhibit` skill tells the agent to set acceptance criteria first, prove each one, check the data behind any change to tables or models, and keep the project's test, architecture and deployment documents up to date. In Claude Code, Exhibit also records what the agent really ran and changed.

**Why teams use it**

- **It catches what a green build misses.** Row counts, keys, reconciliation with the source and totals are checked against the data, not just the code. In the demo, that's how the 1,388.00 a passing `dbt build` left out was found.
- **Proof, not promises.** Each criterion gets its saved output and a result, and the verdict follows from the rows. A reviewer opens one folder, or runs the checks again with `exhibit.py recheck --run`.
- **It's enforced in Claude Code.** The agent writes its criteria before its first edit, and can't say "done" without current evidence. You keep the last word with `/exhibit:accept`.
- **It uses what you already have.** Your own test runner, dbt and database tools. Python's standard library only, no server, account or telemetry, and Word and Excel files without Office.

**Quick start.** In Claude Code, run the two install lines below, open your project and ask for a change, such as "Add the customer's name to fct_orders." The agent writes its criteria, makes the change, proves it and ends with a verdict:

```
VERDICT: DONE
Test round: not run. verify checks the change; verify --full, or the pre-push hook, runs every test case
Documents updated: Test-Cases.xlsx (REQ-009, TC-035), Architecture.docx (Orders)
```

**New since the last release,** from running Exhibit on real projects (details in the [changelog](CHANGELOG.md)):
- Criteria really come first: in Claude Code, the session's first edit waits until a task is open.
- Checks you can trust: a failed check always runs again, a program that isn't found is a failure even behind a pipe, and checks write no `.pyc` files.
- Faster verifies: a check can say which files it reads (`[reads: src/**]`, or the team's `reuse` list), and isn't run again after an edit to anything else. A passing check shows its summary, not pages of progress dots.
- Windows: `shell: bash` or `shell: powershell` runs checks in the shell you use, with a warning for paths cmd.exe can't start.
- Tidy test cases: a changed command updates its test case, and `exhibit.py docs retire TC-004 "why"` retires one.
- Lighter setups: `documents: false` keeps the checks and the gate without the documents in `docs/`.

## Install

**Claude Code**

```
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

Needs Python 3.8 or later. There's nothing else to install.

**Cursor:** open **Customize**, choose **From GitHub Repository**, and enter `https://github.com/nageshnaik92/exhibit`.

**Codex:** run this, then start `codex`, open `/plugins` and install Exhibit.

```
codex plugin marketplace add nageshnaik92/exhibit
```

**GitHub Copilot CLI**

```
copilot plugin marketplace add nageshnaik92/exhibit
copilot plugin install exhibit@nageshnaik92
```

**Other agents**

```
npx skills add nageshnaik92/exhibit
```

**Other agents get the method and the evidence table, not the stop gate.** The gate, the ledger and `/exhibit:accept` need Claude Code's hooks. Only Claude Code has been tested so far. See [compatibility](docs/guide.md#compatibility) for what each agent gets.

**Without scripts or hooks:** the [directory edition](directory-edition/README.md) is the method as Markdown only, with no gates. Install one edition or the other, not both.

## Update

| Agent | Command |
|---|---|
| Claude Code | `claude plugin marketplace update nageshnaik92`, then `claude plugin update exhibit@nageshnaik92`, then start a new session |
| Codex | `codex plugin marketplace upgrade nageshnaik92` |
| GitHub Copilot CLI | `copilot plugin update exhibit` |
| Other agents | `npx skills update exhibit` |

To get updates automatically in Claude Code, open `/plugin`, go to **Marketplaces**, select `nageshnaik92` and turn on auto-update.

## Try it

Start a new session in your project and ask for something. Exhibit joins in by itself when a task changes files.

| Ask | What happens |
|---|---|
| "Add the customer's name to fct_orders." | Before it starts, the agent records the row count, key counts and columns. Afterwards it checks that each order is still there once, that no key is null, that every order in the source is in the table and the other way round, and that `dbt build` passes. A join that duplicates orders is caught |
| "Add an Export button to the Orders page and show me that it works." | It tests the button in a browser, opens and describes the screenshot, and adds test cases to the workbook |
| "Run an Exhibit test round and tell me what fails." | It runs every automated test case and records who ran them, when, and each result |

Each task ends with a few lines like these:

```
VERDICT: DONE WITH 1 UNVERIFIED
Test round: 33 passed, 0 failed, 1 not run
Need to check separately: #5 Export button on a phone
```

### Try the demo

[examples/duckdb-orders](examples/duckdb-orders/) is a small dbt project on DuckDB, with made-up orders, items and payments. It runs on your computer with no server or account. You need Git, Python 3.11 or later, and Claude Code:

```
git clone https://github.com/nageshnaik92/exhibit
python exhibit/examples/duckdb-orders/scripts/start.py ~/exhibit-demo
```

Then paste the line that `start.py` prints, which starts Claude Code in the demo with Exhibit loaded. On Windows, use `py -3.12` in place of `python`. [DEMO.md](examples/duckdb-orders/DEMO.md) gives the prompts to try and what to expect.

## What you get

As your agent works, Exhibit builds up the project's documents in `docs/`:

| Document | What's in it | Built from |
|---|---|---|
| `testing/Test-Cases.xlsx` | Requirements, the test cases that prove them, every test round and a coverage summary | `requirements.csv`, `test-cases.csv`, `rounds/` |
| `architecture/Architecture.docx` | How the project fits together, with diagrams, and screenshots of the real app or real command output | `Architecture.md`, `images/` |
| `deployment/Deployment.docx` | How to set it up, configure it, release it, check it and roll it back | `Deployment.md`, `images/` |

Git keeps only the text files they're built from, so everyone's changes merge cleanly: `docs/.gitignore` leaves out the Word and Excel files, and `exhibit.py docs build` makes them. Each person's newest test rounds are kept, 5 by default (`rounds.keep` in `exhibit.yml`), in `rounds/<person>/`; an older round stays while it holds a test case's latest result. This repo has its own: see the [test cases](docs/testing/test-cases.csv), [architecture](docs/architecture/Architecture.md) and [deployment](docs/deployment/Deployment.md). Each release has the Word and Excel files attached.

**You don't need Excel or Word.** Exhibit writes the files itself on Windows, macOS and Linux. Open them in any app that supports `.xlsx` and `.docx`, or read the same information as Markdown.

**Screenshots** use the Chrome, Edge or Chromium already on your computer, in an empty temporary profile that can't see your tabs or sign-ins.

**To change a Word document,** ask your agent, or edit the `.md` file. Exhibit can't read changes back from Word, but it won't overwrite them without being told to.

**To record a manual test,** fill in the yellow cells on the **Round results** sheet, save, and ask your agent to rebuild the workbook. Without a spreadsheet app, just tell your agent what happened.

**To run everything again,** ask your agent to "run an Exhibit test round".

The agent's working notes and raw logs go in `.evidence/`. They stay on your computer unless you delete the marked lines in `.evidence/.gitignore`.

**In Claude Code, Exhibit also keeps a ledger:** one line for each command the agent runs and each file it edits, in `.evidence/.ledger/`. It's written by a hook, not by the agent. It keeps the text of each command, so it stays on your computer and out of Git. Output is stored only as a hash. You can delete the folder at any time.

## Data checks

For any change to SQL, dbt models, pipelines or loads, the agent checks the data, not just the code, without being asked:

| Check | Passes when |
|---|---|
| Row count against the count before the change | It's the same, or the difference is explained |
| The key is unique, and never null | No key appears twice, and none is missing |
| Keys match the source table, both ways | None are missing and none are extra |
| The columns | Only the intended columns changed |
| Changed columns | They didn't gain nulls |
| dbt tests, in dbt projects | `dbt build` passes |
| A total, when the task is about one | It equals the raw source's total, or the difference is explained in money and rows |

It runs read-only queries with the tools your project already uses: dbt, the Snowflake CLI or SnowSQL, `duckdb`, `psql`, `bq`, `sqlite3`, `sqlcmd`, `mysql` or `mariadb`, `sqlplus`, `dbsqlcli`, or a database tool you've given it. There are guides for BigQuery, Databricks, DuckDB, MySQL and MariaDB, Oracle, Postgres, Redshift, Snowflake and SQL Server, and standard SQL for the rest. If it can't reach the database, it says so rather than guessing. Exhibit refuses to run a check that would change or delete data.

## Commands

| Type | What it does |
|---|---|
| `/exhibit:init` | Sets up the project: `exhibit.yml`, `.gitignore` lines and the documents in `docs/`. It suggests which tables to reconcile, and shows the lines that offer Exhibit to your teammates |
| `/exhibit:report` | Shows the latest evidence, and whether the code changed after it was checked |
| `/exhibit:pr` | Turns the latest evidence into Markdown for a pull request. If `gh` is installed, it offers to add it to the open pull request, and does so only if you say yes |
| `/exhibit:accept <why>` | Accepts work that isn't fully proved, and records why. See [the stop gate](#the-stop-gate) |
| `/exhibit:agents` | Writes or updates `AGENTS.md`, the instructions coding agents read, from your project's real commands. It shows a draft or numbered suggestions first and writes only after your yes. On an existing file, it names each command, script or folder that's gone, with its line |

These are for Claude Code. In other agents, ask in words, such as "set up Exhibit".

The agent runs the rest itself, through `exhibit.py`. Three commands do most of a task: `start` sets it up, `verify` runs every check named in the criteria and writes the evidence, and `results` records what the agent judged. A small code change takes a shorter path, `start --small`.

**Quick by default, full when you want it.** `verify` checks the change: the criteria's checks and the documents, with no test round. A check that passed isn't run again while nothing it reads has changed: every project file, or only the files its `[reads: ...]` or the team's `reuse` list names. `verify --full` also runs every test case, and so does `exhibit.py docs round`, at any time. `/exhibit:init` offers two Git hooks, installed only if you say yes: **pre-commit**, a quick check that the agent's work has evidence, and **pre-push**, which runs every automated test case without changing `docs/`. Add `--no-verify` to the git command to skip them once; `exhibit.py hooks remove` takes them out.

## Team settings

`exhibit.yml` at the root of your repo holds the team's rules. Commit it so everyone gets the same ones. `/exhibit:init` creates it from [the example](exhibit.example.yml), where every setting is explained. All of them are optional:

| Setting | What it's for |
|---|---|
| `data.keys`, `data.reconcile` | Each table's key, and the source it must match, with a tolerance |
| `data.defaults`, `data.never_done_if` | How strict the data checks are, and rules that must always hold, such as no nulls in `customer_id` |
| `data.runner`, `data.dbt_select` | How queries run, and which dbt models are built and tested |
| `ui`, `code` | The app's address, screenshot sizes, and the commands that test and build the project |
| `gate.mode` | `block` (the default) or `warn`, which only tells you what isn't proved |
| `gate.max_blocks_per_request` | How often one request can be sent back, from 1 to 8. The default is 3 |
| `limits` | Stops the agent when the same command keeps failing with nothing changed (5 times by default), and warns when it changes a file back to an earlier version twice. It tells the agent to stop and report after 400 commands and edits in one request, above the busiest real request measured (294). A token budget only warns. The report and the pull request text list each limit reached |
| `skills` | A skill of your own, or your agent provider's, to use in place of one of Exhibit's guides. For your own choice only, use `exhibit.local.yml`, which Git ignores |
| `evidence_dir`, `commit_evidence` | Where the agent's working notes go, and whether the team shares them |
| `documents` | `false` for the checks and the gate without the project documents: nothing in `docs/` is made, updated or checked |
| `reuse` | Checks that aren't run again after an edit to a file they don't read, such as the README |
| `shell` | `bash` or `powershell`: where checks and test cases run. Without it, cmd.exe on Windows and sh elsewhere |

A short example:

```yaml
data:
  keys:
    fct_orders: order_id
  reconcile:
    - model: fct_orders
      against: stg_orders
      key: order_id
      tolerance: 0
gate:
  mode: block
```

Ask the agent to run `exhibit.py config` to check the file. A file with a problem is ignored, and Exhibit says why, so a typo never blocks anyone. The agent follows the file but doesn't change it unless you ask. If it does change it, the stop gate keeps its default rules until the next session, so the agent can't loosen its own checks. `exhibit.json`, with the same settings, works too.

## Check pull requests

A GitHub Action can fail a pull request whose evidence is missing, invalid or out of date. It needs `commit_evidence: true` in `exhibit.yml`, so that the evidence is in the repo:

```yaml
jobs:
  exhibit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: nageshnaik92/exhibit/ci@master
```

It only reads files. With `recheck: "true"`, it also runs the saved checks again, which are the pull request's own commands.

## With superpowers, or on its own

Exhibit works on its own, with whatever way of working you already have. It also works alongside [superpowers](https://github.com/obra/superpowers), and they do different jobs. Superpowers shapes how the work is done: questions first, a plan, tests first, code review. Exhibit checks that the result is true and leaves the proof in the repo, and in Claude Code it enforces that. With both installed, a check is run once and recorded in Exhibit's evidence.

[Exhibit with superpowers](docs/guide.md#exhibit-with-superpowers-or-on-its-own) shows both ways, with what we saw in real runs.

## How it works

```mermaid
flowchart LR
  ask([You ask for a change]) --> criteria[Criteria and baseline first]
  criteria --> work[The change]
  work --> checks[Checks run after the last edit]
  checks --> evidence[EVIDENCE.md and a verdict]
  evidence --> gate{Stop gate: proved?}
  gate -->|yes| done([Done, with the evidence])
  gate -->|no| work
```

The skill tells the agent the method, in any agent. In Claude Code, a hook asks for the criteria before the session's first edit, another records every command and edit, and the stop gate checks the evidence against that record before the agent can say "done". [How it works](docs/guide.md#how-it-works) explains each step.

## The stop gate

In Claude Code, the agent can't finish with "done" or "fixed" if it changed project files and:
- there's no evidence for the task, or it's incomplete
- files changed after the evidence was captured
- the evidence cites a command that the ledger says didn't run after the last edit
- the evidence itself says `NOT DONE`
- the project documents are out of date

Earlier still, the session's first edit to a project file waits until a task is open, so the criteria are written before the work rather than fitted to it afterwards.

Exhibit tells the agent what's missing, and the agent carries on working. Questions, requests for access and an honest "not done" are never stopped. After three tries at one request, Exhibit lets the agent go and tells you what isn't proved.

**You have the last word.** To accept the work as it is, type this with your reason:

```
/exhibit:accept Hotfix for a live outage, full checks tomorrow
```

- Only you can do this. Claude Code doesn't let the agent run the command.
- It covers the files exactly as they are now. If one changes, the gate applies again.
- Exhibit records who accepted, when, why and what wasn't proved, in `docs/testing/accepted/`. It's also shown in the test report and the workbook. **These are shared through Git,** so keep anything private out of your reason.

If the agent is still trying, press Esc first.

## What it costs

In the [benchmark](benchmark/README.md), the demo task took about 19 turns and $0.54 with Exhibit, and 12 turns and $0.37 with no plugin, on Claude Opus 5.5. That's 40% less than the version before. On the cheapest model tier, telling the agent to write criteria before its first edit stopped the gate from sending it back (0 of 20 runs, against 19 of 20 without), and cut the hardest tasks' cost by a third. On tasks Exhibit was never tuned on, it got 11 of 12 right and so did Claude with no plugin: what you pay for is the saved proof and the gate. The page has every result and a way to work out what it's worth to you.

## Privacy

**Exhibit collects nothing and sends nothing.** It has no server, account or telemetry. Everything it writes is a file in your own project:

| What | Where | Who sees it |
|---|---|---|
| The text of each command the agent runs, its exit code, and the path and hash of each file it edits | `.evidence/.ledger/` | Only you. Git ignores it |
| Evidence, screenshots, command output, and the data checks' queries and results | `.evidence/` | Only you, unless you choose to share it |
| Test, architecture and deployment documents, with the Git name of whoever did the work | `docs/` | Anyone who can see your repo |

- When the agent finishes, the stop gate reads its last message to see whether it says the work is done. The message isn't stored.
- Test rounds run your project's own commands, data checks query your own database with your own tools, and screenshots open the page the agent asks for. Those can use the network if your project does. Exhibit itself connects to nothing: to take a screenshot it starts your own browser with an empty profile and controls it over a local connection on this computer (127.0.0.1) only.
- Data checks save counts, sums and keys, not other columns, so customer details stay out of the evidence.
- Exhibit never runs a check, test case or captured command that would delete, drop, truncate, update, insert, force-push or fully refresh. It marks the case as not run and says why.
- A command's text can include a password if one was typed into it. Exhibit masks private keys, well-known tokens, passwords in database addresses, and any `mask:` patterns you set, in the ledger and in the output it saves. It can't recognise every secret. Delete `.evidence/.ledger/` at any time. Exhibit keeps files until you delete them.

## What Exhibit runs

Everything below is in this repository as readable source. Nothing is downloaded or installed.

**Hooks, in Claude Code.** Each runs `scripts/exhibit.py` with the first Python it finds (`python3`, `python` or `py`; the criteria check, which runs before edits, tries `py -3` first), standard library only. A hook that fails is ignored, so it can't break your session.

| Hook | When | What it reads | What it does | Can it stop the agent? |
|---|---|---|---|---|
| Criteria first (`PreToolUse`, file edits only) | Before each file edit | The file's path and new text, the task folders and the ledger | Once per session, if no task is open, refuses the first edit to a project file and tells the agent to start the task and write `CRITERIA.md` first. Task files, files outside the project and Git-ignored files don't count. Always refuses an edit to the ledger or `docs/testing/accepted/`, and notes new text that names them | That first edit, which the agent then makes again, and every edit to Exhibit's records. `gate.mode: warn` makes the first a note |
| Ledger (`PostToolUse`, `PostToolUseFailure`) | After each command or file edit | The command's text, its exit code, the edited file's path and content hash | Adds a line to `.evidence/.ledger/`, and may add one short note to the agent's context, such as telling it to stop and report after 400 commands and edits (`limits.tool_calls`) | Only when the same command fails 5 times in a row with nothing changed (`limits.same_failure`) |
| Stop gate (`Stop`) | When the agent finishes | Its last message, the task folder and the ledger | Checks the evidence against the files | Yes: it sends the agent back to prove the work, at most 3 times per request (`gate.max_blocks_per_request`), then lets it stop with a note. `gate.mode: warn` never stops it |
| Accept (`UserPromptExpansion`, `/exhibit:accept` only) | When you type the command | What you typed | Records your decision | No |

**Git hooks, only if you install them** (`exhibit.py hooks install`, offered by `/exhibit:init`). Git runs them, in any agent or none. They never overwrite a hook that isn't Exhibit's.

| Hook | When | What it does | Can it stop the commit or push? |
|---|---|---|---|
| pre-commit (`exhibit.py precommit`) | Before each commit | Compares the files with the newest evidence and the ledger. No tests run | Only when the ledger shows the agent changed files that no evidence or decision covers. A person's own changes never stop it |
| pre-push (`exhibit.py prepush`) | Before each push | Runs every automated test case, or the newest task's saved checks, and leaves `docs/` as it was | When one fails |

**Programs, only when the agent or you ask for them:**
- `git`, to read file lists and hashes, your Git name and the hooks folder: `rev-parse` (including `--git-path hooks`), `ls-files`, `check-ignore`, `config user.name`, `describe`, `diff-files` and `hash-object` without `-w`. Nothing that writes.
- Your project's own test and check commands: in test rounds, `exhibit.py verify`, `exhibit.py recheck --run`, `exhibit.py docs capture` and the pre-push hook. Any that would change or delete data is refused.
- Your Chrome, Edge or Chromium for screenshots, with an empty temporary profile, controlled over a local connection (127.0.0.1). Or Playwright, through `skills/exhibit/scripts/shot.mjs`, if your project already has it.

**Files it writes:** only in your project, in `.evidence/` and `docs/`, plus the two Git hooks in the folder `git rev-parse --git-path hooks` names, if you install them. It never changes Claude Code's settings or permission rules: `/exhibit:init` shows the lines for `.claude/settings.json` and leaves adding them to you.

**What it sends or fetches:** nothing.

**Not part of the plugin:** `tests/`, `benchmark/`, `evals/`, `ci/`, `examples/` and `.github/` are for developing Exhibit and checking pull requests. `directory-edition/` is a separate plugin, with no code of its own. The plugin never runs them. The benchmark and the evals run Claude Code on your own account, only when you start them.

## If something goes wrong

| What you see | What to do |
|---|---|
| The agent is stopped, but you're happy with the work | Type `/exhibit:accept` and why |
| Nothing is recorded or stopped | Check that `py -3`, `python3` or `python` runs Python 3.8 or later, then start a new session. `/hooks` lists Exhibit's hooks if they're loaded |
| "The project documents need attention" | Ask the agent to run `exhibit.py docs check` and fix what it lists |
| "can't be written" | Close the workbook or Word document, then try again |
| "Exhibit couldn't use exhibit.yml" | Ask the agent to run `exhibit.py config` and fix the line it names. Until then the defaults apply |
| You want to see if the checks still give the same results | Ask the agent to run `exhibit.py recheck`, read the list, then `exhibit.py recheck --run`. It runs only checks that read |
| The agent's first edit was refused | That's Exhibit asking for the criteria first. The agent starts the task, writes `CRITERIA.md` and makes the edit again. It happens once per session |
| You want warnings instead of stops | Set `gate.mode: warn` in `exhibit.yml` |
| You don't want the documents in `docs/` | Set `documents: false` in `exhibit.yml`. The checks, the evidence and the gate stay |
| A test case no longer applies | Ask the agent to retire it: `exhibit.py docs retire TC-004 "why"` |
| You want to turn it off | `/plugin disable exhibit@nageshnaik92` |

Anything else: [open an issue](https://github.com/nageshnaik92/exhibit/issues) with the message you saw. Leave out anything private.

## Questions

Credentials, speed, turning it off, Windows, VS Code and other agents: see the [questions](docs/guide.md#questions).

## Roadmap

Planned, not promised:
- Criteria taken from your tickets and documents, through connectors you already have
- What a change affects downstream, beyond dbt
- Deeper checks for Snowflake and Databricks
- Harder benchmark tasks, on more models
- Testing in Cursor, Codex, GitHub Copilot CLI and others

Ideas and votes are welcome in the [issues](https://github.com/nageshnaik92/exhibit/issues).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Python 3.8+, standard library only:

```
python tests/run.py
```

Users only get an update when the version changes. Before merging something they should receive, set the next version for every agent's plugin with one command. It also turns the changelog's Unreleased section into that version, dated:

```
python scripts/set_version.py 1.1.1
```

For security problems, see [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE). Made by [Nagesh Naik](https://github.com/nageshnaik92), a data architect.
