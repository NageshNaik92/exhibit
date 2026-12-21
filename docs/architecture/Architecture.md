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
  ledger -->|is checked by| gate{Stop gate}
  cli -->|runs| tests[The project's own tests and commands]
  cli -->|drives| browser[Installed browser]
  text --> cli
  cli -->|builds| office[(Excel and Word files)]
```

1. The **skill** is the method, in plain Markdown. The agent reads it when it starts a task.
2. The **agent** writes criteria, makes the change, and updates the text files in `docs/`.
3. The **commands** do what an agent shouldn't be trusted to do from memory: run the tests, record the real results, capture real output, take screenshots, and build the Office files.
4. The **hook** records what the agent ran and changed. Claude Code runs it after each tool call, so the agent doesn't decide what goes in.

5. The **stop gate** is a second hook, which runs when the agent finishes. If the agent says the work is done but it isn't proved, the gate sends it back with the reason.

The ledger and the gate work in Claude Code only. Other agents follow the skill, but nothing holds them to it.

## How the stop gate decides

```mermaid
flowchart TD
  stop([Agent finishes]) --> changed{Changed project files?}
  changed -->|no| go([Let it go])
  changed -->|yes| claim{Says it's done?}
  claim -->|no| go
  claim -->|yes| accepted{Accepted by the user?}
  accepted -->|yes| go
  accepted -->|no| proved{Proved?}
  proved -->|yes| go
  proved -->|no| tries{Three tries already?}
  tries -->|no| block([Send it back with the reason])
  tries -->|yes| tell([Let it go and tell the user])
```

"Proved" means that the evidence is complete, matches the current files, cites only commands that the ledger says ran after the last edit, and gives a verdict that agrees with the message. The project documents must be up to date too.

**The user's override.** The user can type `/exhibit:accept` and a reason. Claude Code tells the hook what was typed, and refuses if the agent tries to run the command. The hook writes the decision to the ledger, with a fingerprint of the files, and to `docs/testing/accepted/` for the team. The gate trusts only the ledger entry, and only while the files still match.

**Limits.** An agent that set out to deceive could still get past it, for example by editing the ledger file or starting another Claude Code session that types the command. The gate is there to catch skipped steps and overconfidence, not an attacker. It also recognises claims by their wording, and lets an unclear message through.

## How data is checked

When a task changes SQL, dbt models, pipelines or loads, the skill sends the agent to the data checks guide. For each changed table, the agent records the row count, key counts and columns before its first edit. After its last edit, it runs the same queries again, plus checks that the key is unique and never null, that keys match the source table both ways, and, in a dbt project, that `dbt build` passes.

Exhibit doesn't connect to any database itself. The agent runs each query with the tool the project already uses, such as dbt, the Snowflake CLI, `duckdb`, `psql` or `sqlcmd`, signed in the way the project already is. Each query and its result are saved in the task folder, and the command goes in the evidence, so the stop gate can check that it really ran.

## Components

| Part | What it's responsible for | Where |
|---|---|---|
| Skill | The six steps, the naming rules, and when to update each document | `skills/exhibit/SKILL.md` |
| Guides | Detail the agent reads when it needs it: evidence, verdicts, the workbook, UI checks and project documents | `skills/exhibit/references/` |
| Data checks | Which checks to run on a changed table, the read-only queries for nine databases, from DuckDB to Oracle, and how to run them with the project's own tools | `references/data-checks.md`, `references/sql/`, `references/runners.md` |
| Templates | Starting points for criteria, evidence and the two Word documents | `skills/exhibit/templates/` |
| Command line | Reads the arguments and calls the parts below | `scripts/exhibit.py` |
| Evidence | Finds task folders, fingerprints the code, checks evidence against the rules and reports on it | `paths.py`, `fingerprint.py`, `evidence.py`, `report.py` |
| Test documents | Loads and checks requirements and test cases, records rounds, and reads changes back from the workbook | `testdocs.py`, `rounds.py` |
| Project documents | Checks, captures and builds the architecture and deployment documents | `projectdocs.py` |
| File formats | Read and write Excel, write Word, read Markdown, lay out diagrams | `xlsx.py`, `docx.py`, `markdown.py`, `diagram.py` |
| Screenshots | Drive an installed Chrome, Edge or Chromium | `browser.py` |
| Ledger hook | Records each command and edit in Claude Code. It runs in the background, and any error is ignored so that it can't disturb the user's work | `hooks/`, `hookio.py`, `ledger.py` |
| Stop gate | Recognises a claim that the work is done, and sends the agent back if it isn't proved. If the gate itself fails, the agent is let go and the user is told | `claims.py`, `gate.py` |
| Override | Records the user's decision to accept work that isn't proved | `commands/accept.md`, `accepted.py` |
| Settings | Reads the team's `exhibit.yml` or `exhibit.json`. The scripts use the evidence folder and the gate's mode and limit. The agent follows the rest, as the skill's guide says | `config.py`, `exhibit.example.yml`, `references/config.md` |
| Setup and commands | `exhibit.py init` sets up a project, safe to repeat. `/exhibit:init`, `/exhibit:report` and `/exhibit:pr` tell the agent what to run and what to ask first | `init.py`, `commands/` |
| Agent instructions | Finds the project's commands, languages and folders, and checks an `AGENTS.md` against them: a removed script, make target or path, a missing definition of done, a file that's too long, or a secret, each with its line. `/exhibit:agents` shows a draft or suggestions and writes only after a yes | `agents.py`, `commands/agents.md`, `references/agents-md.md` |
| Task steps | Start a task, save a check's output with its exit code, and print the outlines of the criteria and the evidence, so the agent spends fewer turns. `recheck` lists the saved checks and can run the safe ones again to compare | `tasks.py` |
| Checks in the criteria | Runs the `test:` and `check:` commands written under each criterion, for the baseline and for `verify`, then writes `EVIDENCE.md` from the results | `checks.py` |
| Limits | Ends the turn when the same command keeps failing with nothing changed, and tells the agent to stop at the team's cap | `limits.py` |
| Skill choice | Says which skill to follow for a step: the team's or the user's choice, else Exhibit's own guide | `skillchoice.py`, `tested-skills.json` |
| Pull request check | Checks committed evidence in CI, with a GitHub Action | `ci.py`, `ci/action.yml` |
| Benchmark | Runs small tasks with planted faults, with and without Exhibit, and grades the files. It isn't part of the plugin's code | `benchmark/` |
| Result files | Reads the test counts from the JUnit XML or dbt `run_results.json` that a run wrote. A file older than the run, or one that can't be read, gives none | `results.py` |
| Secrets | Masks private keys, well-known tokens and the team's `mask:` patterns in saved checks, and finds them in proof files | `masking.py` |
| dbt lineage | Lists the models downstream of a model named in the task, from dbt's `target/manifest.json` | `lineage.py` |
| Read-only guard | Recognises commands and SQL that would change or delete data. Rounds, captures and `exhibit.py run` refuse them, and `validate` reports saved SQL that writes | `safety.py` |
| Running commands | Run the project's commands, with a time limit, and remove private paths from the output | `shell.py` |
| Packaging | One manifest for each agent that has a plugin format | `.claude-plugin/`, `.cursor-plugin/`, `.agents/` |
| Demo project | A dbt project on DuckDB with made-up data, for trying Exhibit. One script sets it up in a folder of its own and another starts it again. It isn't part of the plugin's code | `examples/duckdb-orders/` |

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

```console captured 26c1415daf35
$ python scripts/exhibit.py --help
usage: exhibit [-h] [--version] <command> ...

Proof your agent actually did it.

positional arguments:
  <command>
    fingerprint  print a fingerprint of the current files
    report       show the latest evidence
    validate     check a task's evidence; exits 1 if there are problems
    start        start a task: its folder, who it's for, the team's rules and
                 a CRITERIA.md outline
    baseline     before the first edit: run the checks CRITERIA.md marks
                 [baseline]
    verify       after the last edit: run every check in CRITERIA.md, update
                 the documents and write EVIDENCE.md
    results      say what the checks you had to read show, and write
                 EVIDENCE.md
    run          run a read-only check and save its output with the exit code
                 in the task folder
    recheck      list a task's saved checks; with --run, run the safe ones
                 again and compare
    finish       print the fingerprint and an EVIDENCE.md outline with a row
                 per criterion
    ci           in CI: exits 1 unless committed evidence is valid and matches
                 these files
    init         set up this project: exhibit.yml, .gitignore and the
                 documents; safe to repeat
    config       check exhibit.yml and show the settings in use; exits 1 if it
                 has a problem
    shot         take a screenshot with an installed Chrome, Edge or Chromium
    agents       the agent instructions file, AGENTS.md: facts to write it
                 from, and a check that it still matches the project
    docs         the project documents: testing, architecture and deployment

options:
  -h, --help     show this help message and exit
  --version      show program's version number and exit
```

```console captured a5588c07b2ec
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
    sync      after a change: capture, build, run a round and check, in one
              step
    result    record a manual result without opening the workbook

options:
  -h, --help  show this help message and exit
```

## Data

There is no database. Everything is a file in the user's own project:

| Where | What | Shared through Git |
|---|---|---|
| `docs/testing/` | Requirements, test cases, rounds, the workbook and a Markdown report | Yes |
| `docs/testing/accepted/` | One file for each time the user accepted work that wasn't proved: who, when, why and what was missing | Yes |
| `docs/architecture/`, `docs/deployment/` | Markdown, pictures and Word files | Yes |
| `.evidence/` | Each task's criteria, evidence and raw logs | No, unless the user chooses to |
| `.evidence/.ledger/` | One file per session: each command with its exit code, and each edited file with its hash. Output is kept only as a hash. Also the gate's count of tries | Never |

Rules that must always hold:
- The text files are the source of truth. The Office files can always be rebuilt from them.
- The same text always gives the same Office file.
- A result recorded by a command can't be edited.
- If a build can't finish safely, nobody's changes are lost.
- The fingerprint depends only on the project's files, not on the commit or on Exhibit's own records.

## Decisions

| Decision | Why | Turned down |
|---|---|---|
| Data checks run with the project's own tools | Each warehouse has its own tool and sign-in, and the agent can already run them | A database driver for each warehouse inside Exhibit |
| Read a small, plain part of YAML ourselves | Keeps Exhibit free of anything to install, and a mistake names its line | PyYAML, or JSON only |
| A bad settings file is ignored, with a note | A typo must never block the team | Stopping until it's fixed |
| Settings the agent changes don't loosen the gate in that session | Otherwise a stopped agent could turn the gate off | Trusting the file as it is |
| Python standard library only | Works after install with nothing else to set up | `openpyxl`, `python-docx`, which need installing |
| Text files as the source, Office files built from them | Git can't merge Excel or Word files | Editing the Office files directly |
| Drive an installed browser directly | Most computers have Chrome or Edge, but not Node | Playwright only, though it's still supported |
| Hooks in `hooks/claude-code.json` | Other agents load `hooks/hooks.json` by default, and their formats differ | The default file name |
| One override covers the files exactly as they are | The user accepts what they've seen, not what comes next | An override for the whole task or session |
| The override is a typed command | Claude Code can tell that the user typed it | A choice shown by the agent, which would word the question |
| The gate stops after three tries | An agent that can't fix something must not loop | Blocking until it's proved |
| The hook tries `python3`, `python`, then `py` | On Windows the first two can be placeholders that only open the Microsoft Store | `python3` only |
| Mermaid flowcharts, drawn as Word shapes | One source gives a diagram on GitHub and in Word | Sending diagrams to an online service |
| `PASS`, `FAIL`, and honest gaps | "Should work" hides risk | Partial or confidence scores |
| Raw logs stay private | They can contain anything | Sharing all evidence through Git |
| The demo is copied to a folder of its own | Exhibit works from the Git repo that holds the project, so the demo needs a repo of its own | Running it inside the Exhibit repo |
| The demo's scripts are Python | One script works the same on Windows, macOS and Linux | A shell script and a PowerShell script |
| Scripts print what the agent needs next | Each turn rereads the whole conversation, so a turn saved is the biggest saving | A longer skill that explains each step |
| A check that would change data is refused, not just discouraged | An instruction can be skipped; code can't | Trusting the skill's read-only rule |
| The commands that prove a criterion are written under it | One command can then run them all, and a reader sees how each was proved | A separate step for each check |
| A repeated failure ends the turn, a token budget only warns | The same failure with nothing changed is a fact. A token count is an estimate | Stopping on tokens |
| Exhibit's guide unless a skill is named or tested | A similar name doesn't mean equal quality | Picking a provider's skill by its description |
| A template section still to write is a note | Writing two documents in full turned a small change into a large one | Blocking until every section is written |
| `AGENTS.md` is written only after the user's yes | It's the team's file, read by every agent, and a wrong command in it misleads all of them | Writing or fixing it automatically |
| `agents check` reports facts, not guesses | A program that isn't installed here may be installed elsewhere, so it's a note, not a problem | Failing on every command it can't find |
| The demo's data has the gaps real data has | A model can build and pass its tests while a total leaves something out, and that's what the data checks are for | Clean data with one obvious mistake to find |
