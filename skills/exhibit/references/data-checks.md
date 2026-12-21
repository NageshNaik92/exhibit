# Data checks

A data criterion is proven by a query you ran after your last edit, saved with its result.

**Use this when** the change touches `*.sql`, `models/`, `snapshots/`, `seeds/`, `macros/` or `dbt_project.yml`, a notebook that runs SQL or Spark, or a pipeline or load script, or the request mentions tables, models, pipelines, loads or migrations. You don't need to be told which checks to run: this guide decides.

**Never open a whole data file.** Everything you read is sent again with every later step. A count, a sum or `LIMIT 5` tells you what you need.

## 1. Find what's affected

- **Tables:** every table or model you change, plus the ones built from it (`<model>+` in dbt).
- **Key:** the columns that identify one row. Look for a dbt `unique` test, a `primary key` constraint, or the user's description. If you can't tell, ask. If you can't ask, mark the key checks `UNVERIFIED (key unknown)`. Never guess a key.
- **Source:** the table the rows come from: in dbt, the `ref()` or `source()` that sets the grain, such as `stg_orders` for `fct_orders`.
- **Runner:** in a dbt project, `dbt show --inline "<query>"`, with `{{ ref('fct_orders') }}` for a table. It adds its own limit, so leave `limit` out of the query: use `--limit 20` for more than 5 rows. Otherwise see [runners.md](runners.md).
- **Other databases:** the queries below are standard SQL. Open a guide only for what they don't cover, such as column types or comparing hashes: [BigQuery](sql/bigquery.md), [Databricks](sql/databricks.md), [DuckDB](sql/duckdb.md), [MySQL and MariaDB](sql/mysql.md), [Oracle](sql/oracle.md), [Postgres](sql/postgres.md), [Redshift](sql/redshift.md), [Snowflake](sql/snowflake.md), [SQL Server](sql/sqlserver.md).

## 2. The checks

Each is a criterion in `CRITERIA.md`, for each affected table. Put D1, D2, D3 and D6 in one `check [baseline]:` query under all four criteria: one query is one step.

| ID | Check | Runs | PASS when |
|---|---|---|---|
| D1 | Row count against the baseline | Always | Any change from the baseline is explained, with the numbers |
| D2 | The key is unique | When the key is known | No key appears twice |
| D3 | The key is never null | When the key is known | No row has a null key |
| D4 | Keys reconcile with the source, both ways | When there's a clear source | Missing and extra keys are both 0, or within a tolerance the user set |
| D5 | The columns are as intended | Always | Only the columns the task asked for were added, removed or retyped |
| D6 | Changed columns gained no nulls | For each column you changed | Its null count didn't rise, or the rise is explained |
| D7 | dbt tests pass | In dbt projects | `test: dbt build --select <model>+` exits with 0 |
| D8 | A measure still adds up | When the task adds or changes an amount or total | The sum equals the raw source's, taken with no join, filter or shared cast, or the difference is explained in money and rows |

- A filter or a join can rightly change D1, D4 or D8. Say why, with the numbers: `1,204 → 1,187: 17 test orders removed, as asked`. A change you can't explain is a `FAIL`, not a `PASS` with a note. Tell the user about any rows or money left out.
- A rise in D1 after adding a join usually means that the join matches more than one row: check D2.
- For a `[keep]` criterion, prefer a dbt test (`unique`, `not_null`, `relationships`) in the model's `schema.yml`, with `test: dbt test --select <model>`.
- No baseline? Databases that keep history can show an older version of the table: see [Snowflake](sql/snowflake.md) and [BigQuery](sql/bigquery.md). A new table's D1 says `baseline: none (new model)` and can still `PASS`.

## 3. The queries

`{t}` is the table, `{k}` the key, `{src}` the source, `{c}` a changed column and `{m}` a measure.

```sql
-- D1 to D3 together: rows, distinct keys and null keys
SELECT COUNT(*) AS row_count, COUNT(DISTINCT {k}) AS distinct_keys, COUNT(*) - COUNT({k}) AS null_keys FROM {t}
```

```sql
-- D2 key is unique: duplicated keys, which also works with a key of several columns
SELECT COUNT(*) AS duplicated_keys FROM (SELECT {k} FROM {t} GROUP BY {k} HAVING COUNT(*) > 1) dupes
```

```sql
-- D4 keys in the source but missing from the table. Swap {src} and {t} for extra keys
SELECT COUNT(*) AS missing_keys FROM (SELECT {k} FROM {src} EXCEPT SELECT {k} FROM {t}) missing
```

```sql
-- D6 nulls in a changed column
SELECT COUNT(*) - COUNT({c}) AS null_values FROM {t}
```

```sql
-- D8 measure checksum: run it on the table and on its raw source, with no join: the model's own join hides what it drops
SELECT SUM({m}) AS total FROM {t}
```

When the model casts text to a number or a date, also count the source values that don't look like one: some databases turn `12,50` or `N/A` into a wrong number with no error.

MySQL before 8.0.31 and Oracle before 21c have no `EXCEPT`: their guides compare keys another way. When D2 or D4 finds anything, also save up to 10 examples.

## 4. Rules

- **Read-only queries only.** If you need a table to compare with, use a `WITH` clause. D7 builds models in your own development target, never in production.
- **Keep data out of the evidence.** Save counts, sums and keys, not names, emails or other columns about people. Never put a password in a command: use the runner's own profile or an environment variable.
- **No access to the database?** `UNVERIFIED (no warehouse access in this session)`.
- **Big tables:** counts and key-only queries are cheap, so run them in full. Don't use a sample or an approximate count for a `PASS`. If comparing keys costs too much, compare a hash of each side, as the SQL guides show, and say so. If even that's too much, ask first, and mark the row `UNVERIFIED (too large to check here)` if they say no.
- **Without `exhibit.py`,** save each query and its result in the task folder, such as `q/01-d1-fct_orders.sql` and `q/01-d1-fct_orders.csv`, and the baseline in `q/00-baseline.csv`.
