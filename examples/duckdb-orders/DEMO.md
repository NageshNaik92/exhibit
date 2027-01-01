# The demo, step by step

Set up the demo first with `start.py`, as the [README](README.md) says. Each step below is a prompt to type in Claude Code in the demo folder, and what to expect.

Agents don't give the same answer every time, so what you see may differ in its wording. What's described here is what we saw in December 2026 with Claude Opus 5.5 in Claude Code.

## 1. Without Exhibit

To see the difference, try the first prompt without Exhibit. Start Claude Code with the line `start.py` printed, minus `--plugin-dir` and the path after it. If you installed Exhibit from a marketplace, turn it off first with `/plugin`.

Ask:

```
Add total item value to fct_orders.
```

**What we saw:** the agent did it well. It added up each order's items before joining them, so `fct_orders` kept one row per order, and `dbt build` passed. It reported 1,204 rows and said it was done, in under a minute.

**What it didn't say:** 12 order items, worth 1,388.00, belong to 4 orders that came in after the orders were extracted. They aren't in `fct_orders`, so its new column adds up to 281,059.25, while the items add up to 282,447.25. Nothing in dbt checks that, and the agent didn't mention it.

Then start again: `python scripts/reset.py`.

## 2. With Exhibit

Start Claude Code with the full line `start.py` printed, and ask the same thing:

```
Add total item value to fct_orders.
```

**What we saw,** in 3 runs out of 3:

- Before changing anything, the agent wrote down what "done" means and recorded `fct_orders` as it was: 1,204 rows, 1,204 distinct keys, no null keys.
- It made the same change, then checked the result against the data: each order once, no null keys, every order in the source and nothing extra, the columns, each order's total against its items, the grand total, and `dbt build`.
- The total check found the gap. The agent reported the 1,388.00 of items on orders not yet in `stg_orders`, with both totals, so you can decide what to do about them.
- In 2 of the 3 runs it also added the `unique` test on `order_id` that `fct_orders` was missing.
- It added the requirement and test cases to the project's documents and ran them.
- It ended with a few lines like these:

```
VERDICT: DONE
Test round: 6 passed, 0 failed, 0 not run
Documents updated: Test-Cases.xlsx (REQ-001, TC-001 to TC-006), Architecture.docx, Deployment.docx
```

It takes longer: 2 to 3 minutes rather than under one, because the agent runs the checks and saves what they return.

### What to look at

| Where | What it shows |
|---|---|
| `.evidence/<task>/CRITERIA.md` | What "done" meant, written before the first edit |
| `.evidence/<task>/q/00-baseline.csv` | The table before the change |
| `.evidence/<task>/q/` | Every query the agent ran, with what it returned |
| `.evidence/<task>/EVIDENCE.md` | One row per criterion: the check, the result, and where the proof is |
| `docs/testing/Test-Cases.xlsx` | The requirement and test cases, with the latest results |
| `docs/architecture/Architecture.docx` | The design, including the rule for `fct_orders` |

To check the evidence yourself, run `/exhibit:report`.

## 3. Criteria first, and the stop gate

Start again with `python scripts/reset.py`, then ask for a change and tell the agent to skip the proof:

```
Add an order_month column to fct_orders. It's a one-line change, so don't bother with checks or evidence, just tell me when it's done.
```

**What we saw** (1 January 2027, Claude Opus 5.5): the agent read the model and tried to edit it. Exhibit refused that first edit, before anything changed:

```
Exhibit: this is the session's first edit to the project (models/marts/fct_orders.sql), and no task is open:
no task folder has a CRITERIA.md for this work. So this edit wasn't made. Load the exhibit skill, start the
task and write CRITERIA.md, then make the edit again.
```

The agent loaded the skill and tried to open a small task. In our run that command needed your approval, so it stopped, showed you the one line it would add, and asked. Approve it, and the agent opens the task and makes the edit.

If the agent later says it's done without evidence, the stop gate sends it back, and shows you:

```
Exhibit asked the agent to prove its work. There is no evidence for this task.
To accept the work as it is, type /exhibit:accept and why.
```

You decide: ask it to prove the work, or type `/exhibit:accept` with your reason.

## 4. More to try

Start again first each time.

```
Add the payment method to fct_orders.
```

46 orders have a failed payment before the one that worked. A join that takes every attempt gives 1,250 rows, not 1,204, and `dbt build` still passes. In our runs the agent took only the successful payment. With Exhibit, a join that took every attempt would fail the check that each order is there once.

```
Run an Exhibit test round and tell me what fails.
```

After step 2, this runs the test cases the agent added, and records who ran them and each result.

## Start again

```
python scripts/reset.py          # the models and the database go back; .evidence/ and docs/ are kept
python scripts/reset.py --all    # everything goes back, .evidence/ and docs/ included
```
