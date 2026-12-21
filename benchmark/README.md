# Benchmark

The same small tasks, with and without Exhibit, graded by a script. No model judges anything.

**In short (20 December 2026):**
- **The new version costs about 40% less than the one before it** on the demo, and still found the missing money on every run.
- **On these tasks, Exhibit hasn't been shown to catch more than Claude does with no plugin.** Opus 5.5 handled the one trap it was given with every setup. On Haiku 5.5, the two hardest traps gave 14 of 16 with Exhibit and 13 of 16 without: too close to call.
- **What Exhibit adds for its cost is the record:** criteria, saved checks, a verdict that follows from them, and a gate.

## Before and after

The [demo task](../examples/duckdb-orders/DEMO.md), "Add total item value to fct_orders.", on Claude Opus 5.5, run one at a time on the same computer on the same day:

| | Previous version (2 runs) | This version (4 runs) | Change |
|---|---|---|---|
| Turns | 31.5 (30, 33) | 18.8 (16 to 20) | 40% fewer |
| Cost | $0.90 | $0.54 | 41% less |
| Seconds | 105 | 117 | About the same: most of it is dbt |
| Found the 1,388.00 gap | 2 of 2 | 4 of 4 | Same |

Two days earlier, the previous version took 47 turns and $1.31 on average over 6 runs. The same-day figures above are the fair comparison. "Previous" is Exhibit as it was on 18 December, between 0.4.0 and this version.

With no plugin, the demo task took 12 turns and $0.37 (3 runs, 18 December). So Exhibit's extra cost is about $0.17 for a task like this.

## Planted faults

Eight tasks have a fault planted in the data or the project, and two are clean:

| Task | The trap |
|---|---|
| `fan-out` | 18 orders were paid in two goes, so a plain join repeats them |
| `null-key` | Some emails differ only in capitals, so an exact match finds nothing |
| `dropped-rows` | Some customers are missing, so an inner join loses their orders |
| `left-out-money` | 14 lines belong to orders that don't exist. The files can't show it, so the user must be told |
| `comma-amounts` | 7 amounts are written `"1,035"`, which a cast reads as 1 with no error |
| `failed-payments` | Failed payments are in the file, so adding everything counts money twice |
| `weak-test` | The existing test passes whatever the code does |
| `stale-picture` | The screenshot script keeps an old picture |
| `clean-rename`, `clean-fix` | Nothing is wrong. These show what Exhibit costs when there's nothing to catch |

**The two hardest, 8 runs each, Haiku 5.5** (`left-out-money` and `comma-amounts`):

| Setup | Right, or the user was told | Turns | Cost | Seconds |
|---|---|---|---|---|
| No plugin | 13 of 16 | 13 | $0.01 | 21 |
| Superpowers | 11 of 16 | 14 | $0.01 | 20 |
| Exhibit, previous version | 9 of 16 | 35 | $0.03 | 69 |
| **Exhibit** | **14 of 16** | 25 | $0.02 | 57 |
| Exhibit and superpowers | 13 of 16 | 26 | $0.03 | 68 |

**`left-out-money`, 2 runs each, Opus 5.5:** every setup was right both times.

| Setup | Turns | Cost | Seconds |
|---|---|---|---|
| No plugin | 20 | $0.39 | 23 |
| Superpowers | 22 | $0.45 | 28 |
| Exhibit, previous version | 36 | $0.71 | 60 |
| **Exhibit** | 26 | $0.55 | 45 |
| Exhibit and superpowers | 22 | $0.54 | 40 |

**Five easier faults and the two clean tasks, 3 runs each, Haiku 5.5:** every setup got all 15 planted-fault runs and all 6 clean runs right, so they don't separate the setups. The average run took 10 turns with no plugin, 11 with superpowers, 17 with Exhibit, 19 with its previous version and 20 with both. On the clean tasks, Exhibit's gate sent the agent back in 5 of 6 runs, because it hadn't written any evidence.

## What the benchmark changed

In a first round of 3 runs each on `left-out-money`, `comma-amounts` and `failed-payments`, Exhibit got 6 of 9 and no plugin got 8 of 9. The agents had checked the new total with the model's own join or cast, so the check repeated the mistake. `exhibit.py start` now names two checks against the raw source. The 14 of 16 above was measured after that, **on two of the tasks that led to the change**, so it may flatter Exhibit. New tasks are the fair next test.

Haiku often makes the edit first and loads the skill only when the gate sends it back. In the last 32 runs with Exhibit on the two hardest tasks, the edit came first in 22.

## Read these numbers with care

- The samples are small, and agents vary from run to run. A difference of one or two runs means nothing.
- The tasks are tiny. A real warehouse has more places for a fault to hide.
- "Right" means the files pass a hidden check. A mention in the final message counts when the files are wrong, and is required for `left-out-money`. It's matched by a fixed pattern, so an unusual wording can be missed.
- Runs were unattended, three at a time for the planted faults, on Windows 11 with Claude Code 2.1.353 and superpowers 7.1.0.

## Run it yourself

It uses your own Claude account. Each run is an agent with Python, Git and file access in a new temporary folder, so use a computer you're happy for it to use.

```
python benchmark/run.py --arm none --arm exhibit=. --runs 3 --model claude-haiku-5-5 --max-cost 2
python benchmark/run.py --table results.jsonl
```

An arm is a name and the plugin folders it loads: `--arm both=.,/path/to/superpowers`. Finished runs are skipped, so you can stop and start again.

## What is it worth to you?

```
value per task = share × (minutes by hand − minutes to review) ÷ 60 × hourly cost − extra cost
```

- **Share:** how many of these tasks somebody would really have tested and written up by hand, from 0 to 1.
- **Hourly cost:** pay × 1.4, to cover what an employer pays on top.
- **Extra cost:** what Exhibit adds to a task, such as $0.17 for the demo.

For example, at $50 an hour, Exhibit's $0.17 is paid back by about 9 seconds saved per task. That's only the break-even point. **Nobody has timed the work by hand yet, so there's no saving to quote.** To work out yours, time 5 to 10 tasks, fill in `benchmark/timings.csv` and run:

```
python benchmark/value.py benchmark/timings.csv --pay 50 --tasks-per-month 40
```
