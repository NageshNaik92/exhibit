# Exhibit: release notes

Exhibit makes a coding agent prove its work before it says "done", with data checks first. It keeps the proof and the project's test, architecture and deployment documents in the repo. In Claude Code, a stop gate holds the agent to it.

This is an early release. It has been tested live in Claude Code on Windows 11. Other agents and live sessions on macOS and Linux are still to be tested: see [compatibility](compatibility.md). For every change, version by version, see the [changelog](../CHANGELOG.md).

## Install

```
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

Needs Python 3.8 or later. Steps for Cursor, Codex, GitHub Copilot CLI and other agents are in the [README](../README.md#install).

## What's in it

**Prove it before saying it.** For any task that changes files, the agent:
- writes checkable criteria before the first edit
- runs a check for each criterion after the last edit
- saves the output
- writes `EVIDENCE.md`, with a verdict that follows from the rows

**Data checks.** For a change to SQL, dbt models, pipelines or loads, the agent records the table first. Afterwards it checks:
- the row count
- that the key is unique and never null
- that keys match the source in both directions
- the columns, and any new nulls
- dbt tests, and any totals the task is about

It runs read-only queries with your project's own tools, and there are guides for nine databases.

**UI checks.** One screenshot per visible outcome, taken with the browser already on your computer, which the agent opens and describes.

**Project documents.** A test workbook (requirements, test cases and every test round), plus architecture and deployment documents as Word files. They're built from text files Git can merge, and no Office is needed.

**In Claude Code:**
- a ledger of every command and edit, written by a hook rather than by the agent
- a stop gate that sends back a "done" that isn't proved
- `/exhibit:accept` for your override, which is recorded

**Team settings** in `exhibit.yml`: keys, reconciliation sources, rules that must always hold, and how strict the gate is. There are also `/exhibit:init`, `/exhibit:report` and `/exhibit:pr`.

**A demo project** in `examples/duckdb-orders`: a dbt project on DuckDB that one script sets up on Windows, macOS or Linux. See [what it shows](../examples/duckdb-orders/DEMO.md).

**With superpowers or on its own.** See [Exhibit with superpowers](with-superpowers.md).

## Known limits

- The stop gate, the ledger and `/exhibit:accept` need Claude Code. Other agents follow the skill but nothing enforces it.
- The gate catches skipped steps and overconfidence, not an agent that sets out to deceive.
- A task with Exhibit takes longer: in the demo, 2 to 3 minutes rather than under one.

## Feedback

[Open an issue](https://github.com/nageshnaik92/exhibit/issues). For security problems, see [SECURITY.md](../SECURITY.md).
