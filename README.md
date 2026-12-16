# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: early release.** To watch it work before using it on your own project, try the [demo project](examples/duckdb-orders/). The `exhibit` skill tells the agent to set acceptance criteria first, prove each one, check the data behind any change to tables or models, and keep the project's test, architecture and deployment documents up to date. In Claude Code, Exhibit also records what the agent really ran and changed, and stops it from saying "done" without proof.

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

Only Claude Code has been tested so far. See [compatibility](docs/compatibility.md) for what each agent gets.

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

### The demo project

[examples/duckdb-orders](examples/duckdb-orders/) is a small dbt project on DuckDB, with made-up orders, items and payments. It runs on your computer with no server or account. One script sets it up in a folder of its own on Windows, macOS or Linux, and [DEMO.md](examples/duckdb-orders/DEMO.md) gives the prompts to try and what to expect.

## What you get

As your agent works, Exhibit builds up the project's documents in `docs/`:

| Document | What's in it | Built from |
|---|---|---|
| `testing/Test-Cases.xlsx` | Requirements, the test cases that prove them, every test round and a coverage summary | `requirements.csv`, `test-cases.csv`, `rounds/` |
| `architecture/Architecture.docx` | How the project fits together, with diagrams, and screenshots of the real app or real command output | `Architecture.md`, `images/` |
| `deployment/Deployment.docx` | How to set it up, configure it, release it, check it and roll it back | `Deployment.md`, `images/` |

They're built from text files so that Git can merge everyone's changes. This repo has its own: see the [test report](docs/testing/Test-Report.md), [architecture](docs/architecture/Architecture.md) and [deployment](docs/deployment/Deployment.md).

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

It runs read-only queries with the tools your project already uses: dbt, the Snowflake CLI or SnowSQL, `duckdb`, `psql`, `bq`, `sqlite3`, `sqlcmd`, `mysql` or `mariadb`, `sqlplus`, `dbsqlcli`, or a database tool you've given it. There are guides for BigQuery, Databricks, DuckDB, MySQL and MariaDB, Oracle, Postgres, Redshift, Snowflake and SQL Server, and standard SQL for the rest. If it can't reach the database, it says so rather than guessing.

## Commands

| Type | What it does |
|---|---|
| `/exhibit:init` | Sets up the project: `exhibit.yml`, `.gitignore` lines and the documents in `docs/`. It suggests which tables to reconcile, and shows the lines that offer Exhibit to your teammates |
| `/exhibit:report` | Shows the latest evidence, and whether the code changed after it was checked |
| `/exhibit:pr` | Turns the latest evidence into Markdown for a pull request. If `gh` is installed, it offers to add it to the open pull request, and does so only if you say yes |
| `/exhibit:accept <why>` | Accepts work that isn't fully proved, and records why. See [the stop gate](#the-stop-gate) |

These are for Claude Code. In other agents, ask in words, such as "set up Exhibit".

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
| `evidence_dir`, `commit_evidence` | Where the agent's working notes go, and whether the team shares them |

Ask the agent to run `exhibit.py config` to check the file. A file with a problem is ignored, and Exhibit says why, so a typo never blocks anyone. The agent follows the file but doesn't change it unless you ask. If it does change it, the stop gate keeps its default rules until the next session, so the agent can't loosen its own checks. `exhibit.json`, with the same settings, works too.

## The stop gate

In Claude Code, the agent can't finish with "done" or "fixed" if it changed project files and:
- there's no evidence for the task, or it's incomplete
- files changed after the evidence was captured
- the evidence cites a command that the ledger says didn't run after the last edit
- the evidence itself says `NOT DONE`
- the project documents are out of date

Exhibit tells the agent what's missing, and the agent carries on working. Questions, requests for access and an honest "not done" are never stopped. After three tries at one request, Exhibit lets the agent go and tells you what isn't proved.

**You have the last word.** To accept the work as it is, type this with your reason:

```
/exhibit:accept Hotfix for a live outage, full checks tomorrow
```

- Only you can do this. Claude Code doesn't let the agent run the command.
- It covers the files exactly as they are now. If one changes, the gate applies again.
- Exhibit records who accepted, when, why and what wasn't proved, in `docs/testing/accepted/`. It's also shown in the test report and the workbook. **These are shared through Git,** so keep anything private out of your reason.

If the agent is still trying, press Esc first.

## Privacy

**Exhibit collects nothing and sends nothing.** It has no server, account or telemetry. Everything it writes is a file in your own project:

| What | Where | Who sees it |
|---|---|---|
| The text of each command the agent runs, its exit code, and the path and hash of each file it edits | `.evidence/.ledger/` | Only you. Git ignores it |
| Evidence, screenshots, command output, and the data checks' queries and results | `.evidence/` | Only you, unless you choose to share it |
| Test, architecture and deployment documents, with the Git name of whoever did the work | `docs/` | Anyone who can see your repo |

- When the agent finishes, the stop gate reads its last message to see whether it says the work is done. The message isn't stored.
- Test rounds run your project's own commands, data checks query your own database with your own tools, and screenshots open the page the agent asks for. Those can use the network if your project does. Exhibit itself connects to nothing.
- Data checks save counts, sums and keys, not other columns, so customer details stay out of the evidence.
- A command's text can include a password if one was typed into it. Delete `.evidence/.ledger/` at any time. Exhibit keeps files until you delete them.

## If something goes wrong

| What you see | What to do |
|---|---|
| The agent is stopped, but you're happy with the work | Type `/exhibit:accept` and why |
| Nothing is recorded or stopped | Check that `python3`, `python` or `py` runs Python 3.8 or later, then start a new session. `/hooks` lists Exhibit's hooks if they're loaded |
| "The project documents need attention" | Ask the agent to run `exhibit.py docs check` and fix what it lists |
| "can't be written" | Close the workbook or Word document, then try again |
| "Exhibit couldn't use exhibit.yml" | Ask the agent to run `exhibit.py config` and fix the line it names. Until then the defaults apply |
| You want warnings instead of stops | Set `gate.mode: warn` in `exhibit.yml` |
| You want to turn it off | `/plugin disable exhibit@nageshnaik92` |

Anything else: [open an issue](https://github.com/nageshnaik92/exhibit/issues) with the message you saw. Leave out anything private.

## Development

Python 3.8+, standard library only.

```
python -m unittest discover -s tests -v
```

Users only get an update when the version changes. Before merging something they should receive, set the next version for every agent's plugin with one command:

```
python scripts/set_version.py 0.1.2
```

## Licence

[MIT](LICENSE)
