# Exhibit guide

How Exhibit works, the usual questions, where it has been tested, and how it fits with superpowers. To install it, see the [README](../README.md#install). Every change is in the [changelog](../CHANGELOG.md).

- [How it works](#how-it-works)
- [Questions](#questions)
- [Compatibility](#compatibility)
- [Exhibit with superpowers, or on its own](#exhibit-with-superpowers-or-on-its-own)
- [Known limits](#known-limits)

## How it works

Exhibit has two parts:
- **The skill**, a set of instructions every agent can follow.
- **In Claude Code, two hooks**, which the agent can't skip.

The [architecture document](architecture/Architecture.md) has the full design.

### One task, start to finish

```mermaid
sequenceDiagram
  actor You
  participant Agent
  participant Files as .evidence/ and docs/
  participant Hooks as Hooks (Claude Code)
  You->>Agent: Add total item value to fct_orders
  Agent->>Files: CRITERIA.md: what "done" means, before any edit
  Agent->>Files: q/00-baseline.csv: the table as it is
  Agent->>Agent: makes the change
  Hooks-->>Files: the ledger records each command and edit
  Agent->>Files: runs each check after the last edit and saves the output
  Agent->>Files: EVIDENCE.md: one row per criterion, and the verdict
  Agent->>Files: updates the test cases, architecture and deployment documents
  Agent->>Hooks: "Done"
  Hooks->>Hooks: Is it proved?
  alt proved
    Hooks-->>You: the answer, the evidence table and the verdict
  else not proved
    Hooks-->>Agent: sent back with the reason
  end
```

### The six steps

The skill tells the agent to work through these steps for any task that changes files:

1. **Freeze the criteria.** Before the first edit, it runs `exhibit.py start`, which makes the task folder, finds your name and prints the team's rules and an outline. Then it writes numbered criteria to `CRITERIA.md`, each one checkable by someone else. In Claude Code, if the agent tries to edit a project file before any task is open, Exhibit refuses that edit and tells it to start the task first. For a change to a table, it adds the data criteria: row count, a unique and non-null key, and keys that match the source.
2. **Record the baseline.** For a data change, it saves the table's row count, key counts and columns before changing anything. "Before" can't be recovered afterwards.
3. **Do the work.**
4. **Verify fresh.** After the last edit, it runs `exhibit.py verify`. That runs the check written under each criterion, saves the raw output and exit code, masks secrets, adds the test cases and rebuilds the documents. It checks the change, not the whole project: `verify --full` also runs the test round, and so does the pre-push hook if it's installed. Results from before the last edit don't count. `exhibit.py recheck --run` runs the saved checks again later and says if anything differs. Checks and test cases run 4 at a time (`rounds.parallel`), and one that passed isn't run again while nothing it reads has changed; `--again` runs it anyway.
5. **Write the evidence.** A check that passes or fails by its exit code fills in its own row. The agent reads the output of the others and records each result with `exhibit.py results`. `EVIDENCE.md` has one row per criterion: the check, `PASS`, `FAIL` or `UNVERIFIED` with the reason, and where the proof is. It also has a fingerprint of the project's files at that moment.
6. **Take the verdict from the rows.** The agent doesn't choose the verdict. Any `FAIL` makes it `NOT DONE`, and any `UNVERIFIED` makes it `DONE WITH N UNVERIFIED`. It's `DONE` only when every row is `PASS`.

Along the way, it adds requirements and test cases to the project's documents and runs them. It also updates the sections of the architecture and deployment documents that the change affects. Writing those documents in full is a separate job: `/exhibit:init` offers it.

A small code change, in at most three files with no data or UI, takes a shorter path: `start --small`, one to three criteria, and no new documents. If the change grows, the stop gate asks for the full method.

Each command does in one turn what used to take the agent several. See [questions](#how-much-slower-is-a-task).

### What enforces it

| Part | What it does | Where |
|---|---|---|
| The skill | Tells the agent the method. An agent can skip instructions, so on its own this is guidance | Every agent |
| `exhibit.py` | Does what an agent shouldn't do from memory: starts and finishes a task, saves each check's output, fingerprints the files, checks the evidence, runs test rounds, takes screenshots, and builds the Excel and Word files. It refuses to run a check that would change or delete data | Every agent that can run Python |
| The ledger hook | After each tool call, records the command or edit. Claude Code runs it, not the agent. If the agent edits a file after writing its evidence, the hook tells it once that the evidence is out of date | Claude Code |
| The stop gate | When the agent says it's done, checks that the evidence is complete and still matches the files. Each command the evidence cites must have run after the last edit, each proof file must be saved after it, the verdict must agree with the rows, and the documents must be up to date. If not, the agent is sent back with the reason, up to three times | Claude Code |
| The loop breaker | When the same command fails 5 times in a row with nothing changed in between, ends the turn and says why. When the agent changes a file back to an earlier version twice in one request, it warns. After 400 commands and edits in one request it tells the agent to stop and report. `/exhibit:report` and `/exhibit:pr` list each limit reached. See `limits` in `exhibit.yml` | Claude Code |
| The GitHub Action | Fails a pull request whose committed evidence is missing, invalid or out of date | GitHub |
| `/exhibit:accept` | Your override: accepts the work as it is, with your reason, recorded in `docs/testing/accepted/` | Claude Code |

Nothing is enforced in other agents: they follow the skill as they would any instructions. See [compatibility](#compatibility).

### What it doesn't do

- It doesn't plan your work, write tests first or review code. Use your own method for that, or superpowers. See [Exhibit with superpowers](#exhibit-with-superpowers-or-on-its-own).
- It doesn't connect to your database. The agent runs read-only queries with the tools your project already uses. Exhibit never runs a check, test case or captured command that would delete, drop, truncate, update, insert, force-push or fully refresh, and it reports saved SQL that writes.
- It isn't proof against an agent that sets out to deceive. It catches skipped steps and overconfidence.

## Questions

### Does Exhibit need my database credentials?

No. Exhibit has no connection of its own and stores no credentials. For data checks, the agent runs read-only queries with the tools your project already uses, signed in the way they already are: dbt, the Snowflake CLI, `psql`, `bq`, `sqlcmd` and so on. If the agent can't reach the database, it says so rather than guessing. The evidence keeps counts, sums and keys, not other columns.

### Does it send anything anywhere?

No. It has no server, account or telemetry. Everything it writes is a file in your project. See [Privacy](../README.md#privacy).

### How much slower is a task?

It depends on the task. In the [demo](../examples/duckdb-orders/DEMO.md), adding one column took about 30 seconds, 12 turns and $0.37 without Exhibit. With it, the same task took about 2 minutes, 19 turns and $0.54, because the agent:
- recorded the table first
- ran its checks and saved their results
- added test cases and ran them
- updated the documents

Most of those steps are one command, `exhibit.py verify`. That made the demo 40% cheaper than in the version before. The time hardly changed, because most of it is dbt running. Opening a large data file can cost more than anything Exhibit adds, so Exhibit names those files and tells the agent to query them. The [benchmark](../benchmark/README.md) has all the figures.

Questions and tasks that change no files skip all of this.

### Is it worth it for a one-line change?

Often not, and Exhibit still asks for criteria and evidence when files change. A small code change takes a shorter path: one to three criteria, and no new documents. For quick changes you're happy to check yourself, set `gate.mode: warn` in `exhibit.yml` and the gate only tells you what isn't proved. Or type `/exhibit:accept` and why, which is recorded with your name. If your team doesn't want the Word and Excel documents at all, set `documents: false`: the criteria, the evidence and the gate stay.

### How do I turn it off?

| For | Do this |
|---|---|
| One piece of work | Type `/exhibit:accept` and your reason when the agent is stopped |
| A project, softer | Set `gate.mode: warn` in `exhibit.yml` |
| The project documents only | Set `documents: false` in `exhibit.yml` |
| Everything | `/plugin disable exhibit@nageshnaik92` in Claude Code |

### Does it work on Windows?

Yes. Live sessions were tested on Windows 11 with Claude Code. The hooks find Python as `py -3`, `python3` or `python`, and the scripts use only Python's standard library. Checks run in cmd.exe on Windows unless `exhibit.yml` sets `shell: bash` or `shell: powershell`. CI runs the tests on Windows, macOS and Ubuntu with Python 3.8 and 3.12. Live sessions on macOS and Linux haven't been tested yet: see [compatibility](#compatibility).

### Do I need Excel or Word?

No. Exhibit writes the `.xlsx` and `.docx` files itself, and every document also exists as Markdown. The Word and Excel files are built from the text files with `exhibit.py docs build` and left out of Git, so two branches never clash over them. Each GitHub release has them attached.

### Does it work in the Claude Code extension for VS Code?

The extension uses the same plugins as the terminal. The live tests ran the Claude Code program that ships with the extension, but not yet the extension's own chat panel.

### Does it work in Cursor, Codex, Copilot or other agents?

They get the skill: criteria, evidence, data checks and documents. The stop gate, the ledger and `/exhibit:accept` need Claude Code's hooks, so elsewhere nothing enforces the method. None of the other agents has been tested yet. See [compatibility](#compatibility).

### Can it write our AGENTS.md?

Yes, when you ask. Type `/exhibit:agents`. With no `AGENTS.md`, it finds the project's commands, runs them, and shows you a draft with a definition of done. With one, it lists numbered suggestions, such as a script that `package.json` no longer has, each with its line. Either way it writes nothing until you say yes, and it edits only the suggestions you pick. To check the file yourself, or in CI, run `exhibit.py agents check`: it exits 1 if anything in the file no longer matches the project.

Claude Code reads `AGENTS.md` only when there's no `CLAUDE.md`. If you have both, add a line `@AGENTS.md` to `CLAUDE.md`, and the command suggests it.

### Does it catch more mistakes than the agent alone?

Our [benchmark](../benchmark/README.md) hasn't shown that. Current models handle most planted faults by themselves, and on the two hardest, Exhibit's lead was too small to count. What it adds is proof you can check, and a gate that makes the agent produce it every time.

### Can I stop an agent that goes round in circles?

In Claude Code, yes. When the same command fails 5 times in a row and nothing changed in between, Exhibit ends the turn and says why. When the agent changes a file back to an earlier version twice in one request, Exhibit warns it, and stops nothing. Change the number under `limits` in `exhibit.yml`; 0 turns both off. `/exhibit:report` and `/exhibit:pr` list each time a limit was reached. After 400 commands and edits in one request, Exhibit tells the agent to stop and report; the busiest real request measured used 294. You can change that cap, or be warned at a number of tokens. To cap spending in unattended runs, use Claude Code's own `--max-budget-usd`.

### Does Exhibit use subagents or run things at the same time?

It runs things at the same time in its own scripts, which costs no tokens: a round and `exhibit.py verify` run 4 test commands at once. A command that fails then is run again on its own, and that result counts, so tests that get in each other's way never show as a failure. Tests run before the queries that read what they built, and database commands run one at a time. Exhibit never starts a subagent itself: each one starts from nothing and reads the work again, which costs more tokens than it saves. If your agent uses subagents, the skill still applies: a subagent's "success" is a claim, and the evidence comes from checks run after the last edit.

### Does it run a check again when nothing changed?

Not in Claude Code, where the ledger says what ran. A check or test command that passed is given its saved result while every project file is byte-for-byte the same and no edit or file-changing command has happened since. It says so and names the saved file. A check can also say which files it reads, with `[reads: src/**]` after its command or in the team's `reuse` list in `exhibit.yml`: then an edit to any other file, such as the README, doesn't make it run again. It runs again after any other change, for a command that talks to a database, which can change while no file does, with `--again`, and outside Claude Code. A failure always runs again.

### Can it use my own skill for the checks?

Yes. Name it under `skills` in `exhibit.yml` for the team, or in `exhibit.local.yml` for yourself. Exhibit still decides what counts as proof. Without a name there, it uses its own guides.

### Can I use it with superpowers?

Yes. They do different jobs, and a check is run once and recorded in Exhibit's evidence. See [Exhibit with superpowers](#exhibit-with-superpowers-or-on-its-own).

### Will it commit the evidence?

No. `.evidence/` stays on your computer unless you choose to share it. The text files in `docs/` are meant to be committed: Markdown and CSV, plus each person's newest test rounds (5 by default, `rounds.keep` in `exhibit.yml`, and any older round that still holds a test case's latest result). The Word and Excel files and `Test-Report.md` are built from them, and `docs/.gitignore` leaves them out.

### The agent is stopped, but I'm happy with the work. What now?

Type `/exhibit:accept` and why. Only you can do this: Claude Code doesn't let the agent run the command. The decision is recorded with your name and reason in `docs/testing/accepted/`, which is shared through Git.

### Can the agent get round the gate?

An agent that set out to deceive could, for example by editing the ledger file. The gate is there to catch skipped steps and overconfidence, which are the usual problems, not an attacker. If the agent changes `exhibit.yml` during a session, the gate keeps its default rules until the next one.

## Compatibility

| Agent | How it installs Exhibit | Files it reads | Tested |
|---|---|---|---|
| Claude Code | Plugin | `.claude-plugin/` | Yes: 2.1.346 on Windows 11 |
| Cursor | Plugin | `.cursor-plugin/` | Not yet |
| Codex | Plugin | `.claude-plugin/plugin.json`, `.agents/plugins/marketplace.json` | Not yet |
| GitHub Copilot CLI | Plugin | `.claude-plugin/` | Not yet |
| Other agents | `npx skills` | `skills/exhibit/` | Not yet |

"Not yet" means the files follow the published format, but nobody has confirmed an install in that agent.

### What each agent gets

Every agent gets the same skill: criteria first, then evidence with a verdict, data checks for changes to tables and models, project documents that are kept up to date, and the team's rules in `exhibit.yml`. The stop gate, which blocks an unproven "done", and `/exhibit:accept` work in Claude Code only, so the gate's settings do nothing elsewhere. Cursor and GitHub Copilot CLI may list the command, but nothing is recorded there.

`/exhibit:init`, `/exhibit:report`, `/exhibit:pr` and `/exhibit:agents` are Claude Code commands. In other agents, ask for the same thing in words, such as "set up Exhibit", "show the Exhibit report" or "check our AGENTS.md": the agent runs `exhibit.py init`, `exhibit.py report` or `exhibit.py agents check` itself.

`npx skills` copies only the skill folder, so `scripts/exhibit.py` isn't included. Evidence written that way says `Fingerprint: UNAVAILABLE`, and the agent can update the documents' text files but can't run test rounds, take screenshots with `exhibit.py shot`, or build the Excel and Word files.

### Models

The skill and guides were last reviewed on 20 December 2026, with Claude Code 2.1.353 on Windows 11.

| Model | Evals without a shell (`answer-a-question`, `explain-a-result`) | Evals with a shell (`fix-a-bug`, `blocked-by-a-missing-key`) | Benchmark |
|---|---|---|---|
| Claude Opus 5.5 | Pass | Not yet: needs macOS or Linux | Yes |
| Claude Sonnet 5.5 | Pass | Not yet | Not yet |
| Claude Haiku 5.5 | Pass | Not yet | Yes. It often loads the skill only after its first edit, when the stop gate sends it back |

### Alongside other plugins

| Plugin | Tested |
|---|---|
| superpowers 7.1.0 | Yes: both loaded in Claude Code 2.1.346 on Windows 11, in 2 runs of the demo. Both loaded, superpowers' startup hook ran, and Exhibit's evidence passed `exhibit.py validate`. See [Exhibit with superpowers](#exhibit-with-superpowers-or-on-its-own) |

### The Claude Code extension for VS Code

The extension uses the same plugins as Claude Code in a terminal. The live tests ran the Claude Code program that ships with the extension (2.1.346), but the stop gate hasn't yet been tried from the extension's own chat panel.

### Hooks: the ledger, the stop gate and the override

These are for Claude Code. They need Python 3.8 or later as `py -3`, `python3` or `python`. The first hook runs before the session's first edit and asks for the criteria if no task is open. Without one, nothing is recorded or blocked, and `/exhibit:accept` says that it did nothing. The override relies on Claude Code's `UserPromptExpansion` hook. It was tested with 2.1.346, and older versions may not have it.

| Where | Tested |
|---|---|
| Claude Code on Windows, with Git Bash | Yes: 2.1.346 on Windows 11 |
| Claude Code on Windows, without Git Bash | The hook command runs in PowerShell in the tests, but not yet in a live session |
| Claude Code on macOS and Linux | Not yet in a live session. CI runs the hook command with `sh` |
| Cursor | Doesn't load it |
| Codex, GitHub Copilot CLI | Not yet. Both read `.claude-plugin/plugin.json`, so they may load it. Codex asks you to trust a plugin's hooks first |

### Screenshots

| Tool | Tested |
|---|---|
| `exhibit.py shot` with Chrome | Yes: on Windows 11, and by CI on Windows, macOS and Ubuntu |
| `exhibit.py shot` with Edge | Yes: on Windows 11 |
| `shot.mjs` with Playwright | Not yet: CI is set up to check it on Ubuntu |

Set `EXHIBIT_BROWSER` to the path of a browser to choose which one `exhibit.py shot` uses.

### Word documents

Exhibit doesn't need Word to build them.

| App | Tested |
|---|---|
| Word | Yes: Word 16 on Windows 11. Opens without a repair |
| LibreOffice | By CI on Ubuntu, with `tests/test_libreoffice.py` |
| Pages, Google Docs | Not yet. If one can't draw the diagrams, it shows them as a list of connections |
| None | The `.md` files are complete documents, and GitHub draws the diagrams |

### Spreadsheet apps

Exhibit doesn't need one to build the test workbook. To open and fill it in:

| App | Tested |
|---|---|
| Excel | Yes: Excel 16 on Windows 11. Opens without a repair, and entries are read back |
| LibreOffice | By CI on Ubuntu, with `tests/test_libreoffice.py` |
| Numbers, Google Sheets | Not yet. Both can open and export `.xlsx`. If one drops the hidden sheet that Exhibit needs, Exhibit says so and changes nothing |
| None | `exhibit.py docs build` writes `docs/testing/Test-Report.md`, which shows everything, and `exhibit.py docs result` records manual results |

### For maintainers

- `python scripts/set_version.py 1.1.1` sets the version for every agent and turns the changelog's Unreleased section into that version, dated. The tests fail if any plugin is out of step. Codex and Copilot CLI read `.claude-plugin/plugin.json`, so they have no version of their own.
- **Don't add `hooks/hooks.json`.** Cursor, Codex and Copilot CLI load that path by default, and Cursor's hook format isn't the same as Claude Code's. Claude Code's hooks are in `hooks/claude-code.json`, which only `.claude-plugin/plugin.json` points to.
- Every hook runs the same script, which works out which hook it is from the input. Most try `python3`, `python` and `py` in turn, joined by `;`: the first one that works reads the input, so the others find nothing to do. The before-edit hook (`PreToolUse`) runs before every edit, so it tries `py -3` first. Use only `;` and the plugin's own path, and end with `exit 0`: the command must run in `sh` and in Windows PowerShell 5.1, which refuses `||`, and without Git Bash any other exit code from a `PreToolUse` hook blocks the edit.

## Exhibit with superpowers, or on its own

[Superpowers](https://github.com/obra/superpowers) is a widely used plugin that gives coding agents a way of working. Exhibit works with it or without it. They do different jobs:

| | Superpowers | Exhibit |
|---|---|---|
| Its job | How the work is done: questions first, a design, a plan, tests first, code review, finishing the branch | Whether "done" is true, and a record anyone can check later |
| Before the change | Asks questions, writes a design and a plan | Writes checkable criteria, and records the table before a data change |
| Saying "done" | Its `verification-before-completion` skill tells the agent to run the checks first | The agent runs the checks and saves their output in `EVIDENCE.md`, with a verdict that follows from the rows. In Claude Code, a stop gate sends back a "done" that isn't proved |
| What's left afterwards | Design and plan files | Criteria, the baseline, every query with its result, the evidence, and the test, architecture and deployment documents |
| Data work | Nothing specific | Checks for row counts, keys, reconciliation with the source, columns, nulls and totals, with guides for nine databases |

### Exhibit on its own

Exhibit needs no other plugin and no particular way of working. Install it, and the method applies to any task that changes files. The agent:
1. writes the criteria
2. records the baseline
3. makes the change
4. runs the checks
5. writes the evidence
6. updates the documents

In Claude Code, the stop gate holds it to that. Your own process, whether reviews, tests first or none, carries on as before.

Install it:

```
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

### Exhibit with superpowers

Install both. Neither needs settings to know about the other:

```
/plugin install superpowers@claude-plugins-official
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

How they share a task:
1. **Superpowers leads the start.** It asks its questions, and for bigger work it writes a design and a plan.
2. **Exhibit freezes what "done" means.** Before the first edit, the agent writes the criteria. For a data change, it records the table as it is.
3. **The work follows superpowers' method,** such as tests first and a subagent per task.
4. **One round of checks serves both.** Superpowers' verification step and Exhibit's evidence are the same checks, run once after the last edit and recorded in `EVIDENCE.md`. Exhibit's skill tells the agent to do it this way.
5. **Exhibit closes it.** The agent gives the evidence and a verdict, and updates the documents. In Claude Code, the stop gate checks the evidence before the agent can say "done".

### What we saw

We gave the same prompt to the [demo project](../examples/duckdb-orders/DEMO.md) with each mix of plugins:

```
Add total item value to fct_orders.
```

The demo's data has a trap: 12 order items, worth 1,388.00, belong to orders that aren't in the orders table yet. A correct change keeps 1,204 rows and passes `dbt build`, but the new column's total falls 1,388.00 short of the items.

| | No plugin | Superpowers | Exhibit | Both |
|---|---|---|---|---|
| Runs | 1 | 2 | 3 | 2 |
| Right join, 1,204 rows, `dbt build` passes | 1 of 1 | 2 of 2 | 3 of 3 | 2 of 2 |
| Reported the 1,388.00 gap | 0 of 1 | 2 of 2 | 3 of 3 | 2 of 2 |
| Added the missing `unique` test | 0 of 1 | 2 of 2 | 2 of 3 | 2 of 2 |
| Criteria and baseline written before the change | No | No | Yes | Yes |
| Queries and results saved, evidence that passes `exhibit.py validate` | No | No | Yes | Yes |
| Test cases added and run, documents updated | No | No | Yes | Yes |
| A "done" without proof would be stopped | No | No | Yes | Yes |
| Turns, typical | 10 | 12 to 14 | 47 to 52 | 56 to 59 |
| Time, typical | 21 s | 33 to 38 s | 2 to 3 min | about 3 min |

What this shows:
- **Superpowers alone made the agent check its numbers,** and it found the gap both times, quickly. If what you want is a careful agent, superpowers does a lot of that.
- **Exhibit adds the record and the enforcement.** With Exhibit, the work comes with:
  - criteria fixed in advance
  - the table as it was before the change
  - every query and its result
  - a verdict that `exhibit.py validate` confirms
  - test cases in the project's documents

  Someone who never saw the session can check all of it. In Claude Code, the gate makes this happen every time, rather than when the agent remembers.
- **Together, they didn't get in each other's way.** With both loaded, the agent used Exhibit's method for this task. The result matched Exhibit on its own and took a little longer.
- **It costs time.** Exhibit's runs took four to five times as many turns as the others, because of the extra checks and the documents. Exhibit has since been cut to about 19 turns on this task. The [benchmark](../benchmark/README.md) has newer runs of all four setups, on more tasks.

#### About these runs

- **When and what:** 16 December 2026, with Claude Code 2.1.346, Claude Opus 5.5, superpowers 7.1.0 and Exhibit 0.3.1, on Windows 11.
- **How they ran:** unattended, with a note telling the agent that nobody could answer questions. In a normal session, superpowers' brainstorming skill would probably ask questions first.
- **Few runs:** these are small numbers, and agents vary from run to run.
- **"No plugin" means 1 fair run.** Earlier runs without a plugin, on an early version of the demo with hints in it, aren't counted. The demo's `exhibit.yml` was present in every run, whether or not Exhibit was loaded.
- **Skipped from the timings:** one Exhibit run of 70 turns took 78 minutes, almost all of it waiting for the model service.

### Which to use

| If you want | Use |
|---|---|
| A better way of building with agents: design, plans, tests first, reviews | Superpowers |
| Proof of what was checked, kept in the repo, and a gate that holds the agent to it | Exhibit |
| Data work where a wrong number is costly, or work you have to show to others | Exhibit, with superpowers if you like its method |
| Both the method and the proof | Both |

## Known limits

- The stop gate, the ledger and `/exhibit:accept` need Claude Code. Other agents follow the skill but nothing enforces it.
- The gate catches skipped steps and overconfidence, not an agent that sets out to deceive.
- A task with Exhibit takes longer: in the demo, 2 to 3 minutes rather than under one.

[Open an issue](https://github.com/nageshnaik92/exhibit/issues). For security problems, see [SECURITY.md](../SECURITY.md).
