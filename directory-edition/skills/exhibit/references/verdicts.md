# Verdicts

The verdict is calculated from the rows. Go down this list and stop at the first match.

1. **Work can't continue without the human** → `BLOCKED`, plus `Needs: <exactly what>`
2. **Any row is `FAIL`** → `NOT DONE`
3. **Any row is `UNVERIFIED`** → `DONE WITH N UNVERIFIED`, where N is the number of those rows, plus `Need to check separately: <each one as #number and a few words>`
4. **Every row is `PASS`** → `DONE`

There is no "mostly done", "done except for" or "done, pending review".

## Which one is it?

- **`UNVERIFIED` or `BLOCKED`?** If the work is finished but you couldn't run one of the checks, that row is `UNVERIFIED`. If you can't finish the work itself, the verdict is `BLOCKED`.
- **`FAIL` or `UNVERIFIED`?** If the check ran and the answer was no, it's `FAIL`. `UNVERIFIED` is never a softer word for a failure.
- **The failure was there before your change?** It's still `FAIL`. Say it was pre-existing in the Proof cell and cite the proof. The user decides whether it matters.
- **Nearly everything is `UNVERIFIED`?** The rule still gives `DONE WITH N UNVERIFIED`, but say plainly in your message that most of the work is unchecked.

A `BLOCKED` table still has a row for every criterion. Mark the ones you couldn't reach `UNVERIFIED (<reason>)` and list them under `Need to check separately:`.

## Example 1: data, a failing check

The new join returns one row per item, not one per order. `dbt build` passed anyway.

```markdown
| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | One row per order_id | `<the project's query tool> q/01-keys.sql` | FAIL | 3011 rows, 1204 distinct keys · q/01-keys.csv |
| 2 | dbt build passes for fct_orders | `<dbt build for fct_orders>` | PASS | exit code 0 · logs/02-dbt-build.log |

VERDICT: NOT DONE
```

- Wrong message: "Added the item total, and the build passes ✅. There's a small duplication to tidy up."
- Right message: "Not done. The join creates duplicate orders: 3,011 rows for 1,204 orders. I'll aggregate the items before joining, then run every check again."

## Example 2: UI, no browser available

```markdown
| # | Criterion | Check | Result | Proof |
|---|-----------|-------|--------|-------|
| 1 | Existing tests pass | `<the project's test command>` | PASS | exit code 0, 48 passed · logs/01-tests.log |
| 2 | Export button is visible on the orders page | screenshot | UNVERIFIED (no browser tool) | — |

VERDICT: DONE WITH 1 UNVERIFIED
Need to check separately: #2 Export button on the orders page
```

- Wrong message: "The Export button now shows on the orders page."
- Right message: "The Export button is in the code and the tests pass, but I haven't seen it on the page. Please open /orders and check that it's there."
