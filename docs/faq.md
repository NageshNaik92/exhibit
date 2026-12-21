# Questions

## Does Exhibit need my database credentials?

No. Exhibit has no connection of its own and stores no credentials. For data checks, the agent runs read-only queries with the tools your project already uses, signed in the way they already are: dbt, the Snowflake CLI, `psql`, `bq`, `sqlcmd` and so on. If the agent can't reach the database, it says so rather than guessing. The evidence keeps counts, sums and keys, not other columns.

## Does it send anything anywhere?

No. It has no server, account or telemetry. Everything it writes is a file in your project. See [Privacy](../README.md#privacy).

## How much slower is a task?

It depends on the task. In the [demo](../examples/duckdb-orders/DEMO.md), adding one column took about 30 seconds, 12 turns and $0.37 without Exhibit. With it, the same task took about 2 minutes, 19 turns and $0.54, because the agent:
- recorded the table first
- ran its checks and saved their results
- added test cases and ran them
- updated the documents

Most of those steps are one command, `exhibit.py verify`. That made the demo 40% cheaper than in the version before. The time hardly changed, because most of it is dbt running. Opening a large data file can cost more than anything Exhibit adds, so Exhibit names those files and tells the agent to query them. The [benchmark](../benchmark/README.md) has all the figures.

Questions and tasks that change no files skip all of this.

## Is it worth it for a one-line change?

Often not, and Exhibit still asks for criteria and evidence when files change. A small code change takes a shorter path: one to three criteria, and no new documents. For quick changes you're happy to check yourself, set `gate.mode: warn` in `exhibit.yml` and the gate only tells you what isn't proved. Or type `/exhibit:accept` and why, which is recorded with your name.

## How do I turn it off?

| For | Do this |
|---|---|
| One piece of work | Type `/exhibit:accept` and your reason when the agent is stopped |
| A project, softer | Set `gate.mode: warn` in `exhibit.yml` |
| Everything | `/plugin disable exhibit@nageshnaik92` in Claude Code |

## Does it work on Windows?

Yes. Live sessions were tested on Windows 11 with Claude Code. The hooks find Python as `python3`, `python` or `py`, and the scripts use only Python's standard library. CI runs the tests on Windows, macOS and Ubuntu with Python 3.8 and 3.12. Live sessions on macOS and Linux haven't been tested yet: see [compatibility](compatibility.md).

## Do I need Excel or Word?

No. Exhibit writes the `.xlsx` and `.docx` files itself, and every document also exists as Markdown.

## Does it work in the Claude Code extension for VS Code?

The extension uses the same plugins as the terminal. The live tests ran the Claude Code program that ships with the extension, but not yet the extension's own chat panel.

## Does it work in Cursor, Codex, Copilot or other agents?

They get the skill: criteria, evidence, data checks and documents. The stop gate, the ledger and `/exhibit:accept` need Claude Code's hooks, so elsewhere nothing enforces the method. None of the other agents has been tested yet. See [compatibility](compatibility.md).

## Can it write our AGENTS.md?

Yes, when you ask. Type `/exhibit:agents`. With no `AGENTS.md`, it finds the project's commands, runs them, and shows you a draft with a definition of done. With one, it lists numbered suggestions, such as a script that `package.json` no longer has, each with its line. Either way it writes nothing until you say yes, and it edits only the suggestions you pick. To check the file yourself, or in CI, run `exhibit.py agents check`: it exits 1 if anything in the file no longer matches the project.

Claude Code reads `AGENTS.md` only when there's no `CLAUDE.md`. If you have both, add a line `@AGENTS.md` to `CLAUDE.md`, and the command suggests it.

## Does it catch more mistakes than the agent alone?

Our [benchmark](../benchmark/README.md) hasn't shown that. Current models handle most planted faults by themselves, and on the two hardest, Exhibit's lead was too small to count. What it adds is proof you can check, and a gate that makes the agent produce it every time.

## Can I stop an agent that goes round in circles?

In Claude Code, yes. When the same command fails 5 times in a row and nothing changed in between, Exhibit ends the turn and says why. Change the number under `limits` in `exhibit.yml`. You can also cap the commands and edits in one request, or be warned at a number of tokens. To cap spending in unattended runs, use Claude Code's own `--max-budget-usd`.

## Can it use my own skill for the checks?

Yes. Name it under `skills` in `exhibit.yml` for the team, or in `exhibit.local.yml` for yourself. Exhibit still decides what counts as proof. Without a name there, it uses its own guides.

## Can I use it with superpowers?

Yes. They do different jobs, and a check is run once and recorded in Exhibit's evidence. See [Exhibit with superpowers](with-superpowers.md).

## Will it commit the evidence?

No. `.evidence/` stays on your computer unless you choose to share it. The project documents in `docs/` are meant to be committed.

## The agent is stopped, but I'm happy with the work. What now?

Type `/exhibit:accept` and why. Only you can do this: Claude Code doesn't let the agent run the command. The decision is recorded with your name and reason in `docs/testing/accepted/`, which is shared through Git.

## Can the agent get round the gate?

An agent that set out to deceive could, for example by editing the ledger file. The gate is there to catch skipped steps and overconfidence, which are the usual problems, not an attacker. If the agent changes `exhibit.yml` during a session, the gate keeps its default rules until the next one.
