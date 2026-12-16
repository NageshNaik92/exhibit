# Exhibit demo: a small shop in dbt and DuckDB

A dbt project with made-up orders, order items, payments and customers. Everything runs on your computer: DuckDB is a file, and there's no server, account or password.

Use it to watch Exhibit work on a real data change: what it checks, what it saves and what it says before it calls the job done. [DEMO.md](DEMO.md) has the prompts and what to expect.

## Quick start

You need Git, Python 3.11 or later, and Claude Code. The same steps work on Windows, macOS and Linux.

1. Get Exhibit:

   ```
   git clone https://github.com/nageshnaik92/exhibit
   ```

2. Set up the demo in a folder of its own. On Windows use `py -3.12` in place of `python`:

   ```
   python exhibit/examples/duckdb-orders/scripts/start.py ~/exhibit-demo
   ```

   This copies the demo, makes it a Git repo, installs dbt-duckdb in `.venv`, and builds the models. It takes about a minute.

3. Paste the line that `start.py` prints. It opens the demo folder, puts `.venv` first on the PATH and starts Claude Code with Exhibit loaded from your clone.

Then follow [DEMO.md](DEMO.md).

## Start again

From the demo folder:

```
python scripts/reset.py          # the models and the database go back; .evidence/ and docs/ are kept
python scripts/reset.py --all    # everything goes back, .evidence/ and docs/ included
```

## What's inside

| Path | What it is |
|---|---|
| `seeds/` | The made-up data: 1,204 orders, 2,948 order items, 1,226 payment attempts and 300 customers. `scripts/make_seeds.py` makes the same files every time. |
| `models/staging/` | One model per table, with `unique` and `not_null` tests on each key. |
| `models/marts/fct_orders.sql` | One row per order, for reporting. Its key has a `not_null` test but no `unique` test, as in many real projects. |
| `exhibit.yml` | Exhibit's rules for this project: `fct_orders` is keyed on `order_id` and must have every order exactly once. |
| `profiles.yml` | Points dbt at `dev.duckdb` in this folder. |

The data has a few things real data has: orders with no items yet, a few payments that failed before the one that worked, and some items for orders that came in after the orders were extracted.
