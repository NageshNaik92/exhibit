# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: work in progress.** The `exhibit` skill tells the agent to set acceptance criteria first and finish with an evidence table. Nothing enforces that yet: the hooks that block an unproven "done" are still to come.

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

## What gets saved

Each task gets a folder in `.evidence/`, named with the date, your name and the task, such as `20261213-0930-priya-shah-order-totals`. The name comes from Git if it's set there. Exhibit also adds `.evidence/.gitignore`, which decides what Git shares:

| File | Shared through Git |
|---|---|
| `CHECKS.md`: one combined list of everything that should always be true, and how to check it | Yes |
| `checks/`: scripts and queries those checks need | Yes |
| Task folders: each task's criteria, results and proof | No, unless you delete the marked lines in `.evidence/.gitignore` |

To rerun everything in `CHECKS.md`, ask your agent to "run the saved Exhibit checks".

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
