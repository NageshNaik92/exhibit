# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: work in progress.** The `exhibit` skill tells the agent to set acceptance criteria first, prove each one, and keep the project's test, architecture and deployment documents up to date. In Claude Code, a hook also records what the agent really ran and changed. Nothing enforces any of this yet: the hook that blocks an unproven "done" is still to come.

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
