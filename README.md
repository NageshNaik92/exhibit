# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: work in progress.** The `exhibit` skill tells the agent to set acceptance criteria first, prove each one, and keep the project's test workbook up to date. Architecture and deployment documents are next. Nothing enforces any of this yet: the hooks that block an unproven "done" are still to come.

## Install

**Claude Code**

```
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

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

## What you get

As your agent works, Exhibit builds up the project's test documents in `docs/testing/`:

| File | What it's for |
|---|---|
| `Test-Cases.xlsx` | Requirements, the test cases that prove them, every test round and a coverage summary |
| `Test-Report.md` | The same information, readable anywhere, including on GitHub |
| `requirements.csv`, `test-cases.csv`, `rounds/` | The text files that both are built from, so that Git can merge everyone's changes |

This repo has its own: see [the test report](docs/testing/Test-Report.md).

**You don't need Excel.** Exhibit writes the workbook itself on Windows, macOS and Linux. Open it in any spreadsheet app that can save `.xlsx`, or read the Markdown report instead.

**To record a manual test,** fill in the yellow cells on the **Round results** sheet, save, and ask your agent to rebuild the workbook. Without a spreadsheet app, just tell your agent what happened.

**To run everything again,** ask your agent to "run an Exhibit test round".

The agent's working notes and raw logs go in `.evidence/`. They stay on your computer unless you delete the marked lines in `.evidence/.gitignore`.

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
