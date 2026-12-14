# Exhibit architecture

## Purpose

Exhibit is a plugin for coding agents such as Claude Code. It makes the agent prove its work, and keeps a project's test, architecture and deployment documents up to date as the code is built.

It's for anyone who builds with an agent and needs to show what was built and how it was tested. It isn't a test framework: it runs the project's own tests and checks, and records what happened.

## How it fits together

```mermaid
flowchart TD
  user([User]) -->|asks for a change| agent[Coding agent]
  skill[Skill: SKILL.md and guides] -->|tells it how to work| agent
  agent -->|writes| text[(Text files in docs/)]
  agent -->|runs| cli[Commands: exhibit.py]
  agent -->|every tool call| hook[Hook]
  hook -->|records| ledger[(Ledger)]
  cli -->|runs| tests[The project's own tests and commands]
  cli -->|drives| browser[Installed browser]
  text --> cli
  cli -->|builds| office[(Excel and Word files)]
```

1. The **skill** is the method, in plain Markdown. The agent reads it when it starts a task.
2. The **agent** writes criteria, makes the change, and updates the text files in `docs/`.
3. The **commands** do what an agent shouldn't be trusted to do from memory: run the tests, record the real results, capture real output, take screenshots, and build the Office files.

4. The **hook** records what the agent ran and changed. Claude Code runs it after each tool call, so the agent doesn't decide what goes in.

Nothing blocks the agent yet if it skips a step. A hook that compares its claims with the ledger is planned as F05.

## Components

| Part | What it's responsible for | Where |
|---|---|---|
| Skill | The six steps, the naming rules, and when to update each document | `skills/exhibit/SKILL.md` |
| Guides | Detail the agent reads when it needs it: evidence, verdicts, the workbook, UI checks and project documents | `skills/exhibit/references/` |
| Templates | Starting points for criteria, evidence and the two Word documents | `skills/exhibit/templates/` |
| Command line | Reads the arguments and calls the parts below | `scripts/exhibit.py` |
| Evidence | Finds task folders, fingerprints the code, checks evidence against the rules and reports on it | `paths.py`, `fingerprint.py`, `evidence.py`, `report.py` |
| Test documents | Loads and checks requirements and test cases, records rounds, and reads changes back from the workbook | `testdocs.py`, `rounds.py` |
| Project documents | Checks, captures and builds the architecture and deployment documents | `projectdocs.py` |
| File formats | Read and write Excel, write Word, read Markdown, lay out diagrams | `xlsx.py`, `docx.py`, `markdown.py`, `diagram.py` |
| Screenshots | Drive an installed Chrome, Edge or Chromium | `browser.py` |
| Ledger hook | Records each command and edit in Claude Code. It runs in the background, and any error is ignored so that it can't disturb the user's work | `hooks/`, `hookio.py`, `ledger.py` |
| Running commands | Run the project's commands, with a time limit, and remove private paths from the output | `shell.py` |
| Packaging | One manifest for each agent that has a plugin format | `.claude-plugin/`, `.cursor-plugin/`, `.agents/` |

The Python files are in `scripts/exhibit_core/`. They use only the Python standard library.

## How a document is built

```mermaid
flowchart LR
  excel[(Workbook)] -->|people's changes| check{Both changed?}
  text[(Text files)] --> check
  check -->|yes| stop[Stop and explain]
  check -->|no| build[Rebuild]
```

The Excel workbook can be edited, so a hidden sheet records what each cell held when it was built. That's how Exhibit tells a person's change from a newer text file. Word files are built one way only. Each holds a hash of its own content, so a file that was changed by hand is recognised and never overwritten by accident.

## What it looks like

Exhibit has no screens. These are the commands:

```console captured bdf648883220
$ python scripts/exhibit.py --help
usage: exhibit [-h] [--version] <command> ...

Proof your agent actually did it.

positional arguments:
  <command>
    fingerprint  print a fingerprint of the current files
    report       show the latest evidence
    validate     check a task's evidence; exits 1 if there are problems
    shot         take a screenshot with an installed Chrome, Edge or Chromium
    docs         the project documents: testing, architecture and deployment

options:
  -h, --help     show this help message and exit
  --version      show program's version number and exit
```

```console captured 9ef1110a2f54
$ python scripts/exhibit.py docs --help
usage: exhibit docs [-h] <action> ...

positional arguments:
  <action>
    init      create whatever is missing; safe to repeat
    build     read changes from the workbook, then rebuild the Excel and Word
              files
    capture   rerun the commands shown in the documents and update their
              output
    check     exit 1 if anything is missing, broken or out of date
    round     run the test cases and record a test round
    result    record a manual result without opening the workbook

options:
  -h, --help  show this help message and exit
```

## Data

There is no database. Everything is a file in the user's own project:

| Where | What | Shared through Git |
|---|---|---|
| `docs/testing/` | Requirements, test cases, rounds, the workbook and a Markdown report | Yes |
| `docs/architecture/`, `docs/deployment/` | Markdown, pictures and Word files | Yes |
| `.evidence/` | Each task's criteria, evidence and raw logs | No, unless the user chooses to |
| `.evidence/.ledger/` | One file per session: each command with its exit code, and each edited file with its hash. Output is kept only as a hash | Never |

Rules that must always hold:
- The text files are the source of truth. The Office files can always be rebuilt from them.
- The same text always gives the same Office file.
- A result recorded by a command can't be edited.
- If a build can't finish safely, nobody's changes are lost.
- The fingerprint depends only on the project's files, not on the commit or on Exhibit's own records.

## Decisions

| Decision | Why | Turned down |
|---|---|---|
| Python standard library only | Works after install with nothing else to set up | `openpyxl`, `python-docx`, which need installing |
| Text files as the source, Office files built from them | Git can't merge Excel or Word files | Editing the Office files directly |
| Drive an installed browser directly | Most computers have Chrome or Edge, but not Node | Playwright only, though it's still supported |
| Hooks in `hooks/claude-code.json` | Other agents load `hooks/hooks.json` by default, and their formats differ | The default file name |
| The hook tries `python3`, `python`, then `py` | On Windows the first two can be placeholders that only open the Microsoft Store | `python3` only |
| Mermaid flowcharts, drawn as Word shapes | One source gives a diagram on GitHub and in Word | Sending diagrams to an online service |
| `PASS`, `FAIL`, and honest gaps | "Should work" hides risk | Partial or confidence scores |
| Raw logs stay private | They can contain anything | Sharing all evidence through Git |
