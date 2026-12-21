# Exhibit with superpowers, or on its own

[Superpowers](https://github.com/obra/superpowers) is a widely used plugin that gives coding agents a way of working. Exhibit works with it or without it. They do different jobs:

| | Superpowers | Exhibit |
|---|---|---|
| Its job | How the work is done: questions first, a design, a plan, tests first, code review, finishing the branch | Whether "done" is true, and a record anyone can check later |
| Before the change | Asks questions, writes a design and a plan | Writes checkable criteria, and records the table before a data change |
| Saying "done" | Its `verification-before-completion` skill tells the agent to run the checks first | The agent runs the checks and saves their output in `EVIDENCE.md`, with a verdict that follows from the rows. In Claude Code, a stop gate sends back a "done" that isn't proved |
| What's left afterwards | Design and plan files | Criteria, the baseline, every query with its result, the evidence, and the test, architecture and deployment documents |
| Data work | Nothing specific | Checks for row counts, keys, reconciliation with the source, columns, nulls and totals, with guides for nine databases |

## Exhibit on its own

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

## Exhibit with superpowers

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

## What we saw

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

### About these runs

- **When and what:** 16 December 2026, with Claude Code 2.1.346, Claude Opus 5.5, superpowers 7.1.0 and Exhibit 0.3.1, on Windows 11.
- **How they ran:** unattended, with a note telling the agent that nobody could answer questions. In a normal session, superpowers' brainstorming skill would probably ask questions first.
- **Few runs:** these are small numbers, and agents vary from run to run.
- **"No plugin" means 1 fair run.** Earlier runs without a plugin, on an early version of the demo with hints in it, aren't counted. The demo's `exhibit.yml` was present in every run, whether or not Exhibit was loaded.
- **Skipped from the timings:** one Exhibit run of 70 turns took 78 minutes, almost all of it waiting for the model service.

## Which to use

| If you want | Use |
|---|---|
| A better way of building with agents: design, plans, tests first, reviews | Superpowers |
| Proof of what was checked, kept in the repo, and a gate that holds the agent to it | Exhibit |
| Data work where a wrong number is costly, or work you have to show to others | Exhibit, with superpowers if you like its method |
| Both the method and the proof | Both |
