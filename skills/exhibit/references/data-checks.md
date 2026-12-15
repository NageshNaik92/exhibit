# Data checks

A data criterion is proven by a query you ran after your last edit, saved with its result.

**Use this when** the change touches `*.sql`, `models/`, `snapshots/`, `seeds/`, `macros/` or `dbt_project.yml`, a notebook that runs SQL or Spark, or a pipeline or load script, or the request mentions tables, models, pipelines, loads or migrations. You don't need to be told which checks to run: this guide decides.

## 1. Find what's affected

- **Tables:** every table or model you change, plus the ones built from it. In a dbt project, that's the changed models and everything after them (`<model>+`).
- **Key:** the column or columns that identify one row. Look for a dbt `unique` test, a `primary key` constraint, or the user's description. If you still can't tell, ask. If you can't ask, mark the key checks `UNVERIFIED (key unknown)`. Never guess a key.
- **Source:** the table the rows come from. In dbt, the single `ref()` or `source()` in the model. If there are several, reconcile against the one that sets the grain, for example `stg_orders` for `fct_orders`, and say which in the Proof cell.
- **Warehouse:** which database and which runner. Pick the runner as [runners.md](runners.md) explains, then use the SQL guide for that database: [BigQuery](sql/bigquery.md), [Databricks](sql/databricks.md), [DuckDB](sql/duckdb.md), [MySQL and MariaDB](sql/mysql.md), [Oracle](sql/oracle.md), [Postgres](sql/postgres.md), [Redshift](sql/redshift.md), [Snowflake](sql/snowflake.md) or [SQL Server](sql/sqlserver.md). For any other database, the queries below are standard SQL and run on most. Check its own documentation for anything they use that it lacks.

## 2. Record the baseline first

Before your first edit, run D1, D2, D3, D5 and D6 on each table that already exists, plus D8 if a measure matters. Put the numbers in `q/00-baseline.csv`, one row per table and check:

```
table,check,value
fct_orders,D1 rows,1204
fct_orders,D2 distinct order_id,1204
fct_orders,D3 null order_id,0
```

You can't get "before" back afterwards. If you forgot, see whether the database can show an older version of the table: [Snowflake](sql/snowflake.md) and [BigQuery](sql/bigquery.md) can. Otherwise write why on the `Baselines:` line, for example `Baselines: none (new model)`.

## 3. The checks

Run these for each affected table, after your last edit. Each one is a criterion in `CRITERIA.md`, numbered like the others.

| ID | Check | Runs | PASS when |
|---|---|---|---|
| D1 | Row count against the baseline | Always | The count is recorded, and any change from the baseline is explained in the Proof cell |
| D2 | The key is unique | When the key is known | No key appears twice |
| D3 | The key is never null | When the key is known | No row has a null key |
| D4 | Keys reconcile with the source, both ways | When there's one clear source, or the user names one | Keys missing from the table and keys not in the source are both 0, or within a tolerance the user set |
| D5 | The columns are as intended | Always | The only columns added, removed or retyped are the ones the task asked for |
| D6 | Changed columns gained no nulls | For each column you changed | Its null count didn't rise, or the rise is explained |
| D7 | dbt tests pass | In dbt projects | `dbt build` exits with 0 and reports no failures or errors |
| D8 | A measure still adds up | When a criterion mentions a total, or the user asks | The sum equals the baseline, or the difference is explained |

A filter or a join can rightly change D1 or D4. Say why in the Proof cell, with the numbers: `1,204 → 1,187: 17 test orders removed, as asked · q/01-d1-fct_orders.csv`. A change you can't explain is a `FAIL`, not a `PASS` with a note. A rise in D1 after adding a join usually means the join matches more than one row: check D2.

## 4. The queries

Replace `{t}` with the table, `{k}` with the key, `{src}` with the source table, `{c}` with a changed column and `{m}` with a measure. In dbt, use `{{ ref('fct_orders') }}` for `{t}`.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM {t}
```

```sql
-- D2 key is unique: rows and distinct keys
SELECT COUNT(*) AS row_count, COUNT(DISTINCT {k}) AS distinct_keys FROM {t}
```

```sql
-- D2 key is unique: duplicated keys, which also works with a key of several columns
SELECT COUNT(*) AS duplicated_keys FROM (SELECT {k} FROM {t} GROUP BY {k} HAVING COUNT(*) > 1) dupes
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM {t} WHERE {k} IS NULL
```

```sql
-- D4 keys in the source but missing from the table
SELECT COUNT(*) AS missing_keys FROM (SELECT {k} FROM {src} EXCEPT SELECT {k} FROM {t}) missing
```

```sql
-- D4 keys in the table but not in the source
SELECT COUNT(*) AS extra_keys FROM (SELECT {k} FROM {t} EXCEPT SELECT {k} FROM {src}) extra
```

```sql
-- D6 nulls in a changed column
SELECT COUNT(*) - COUNT({c}) AS null_values FROM {t}
```

```sql
-- D8 measure checksum
SELECT SUM({m}) AS total FROM {t}
```

These avoid what some databases reject: Oracle doesn't allow `AS` before the name of a subquery, so there's none. MySQL before 8.0.31 and Oracle before 21c have no `EXCEPT`: their guides compare keys another way.

D5 reads the column list, which each database shows differently: see its SQL guide. D7 is a command, not a query: `dbt build --select <model>+`.

When D2 or D4 finds anything, also save up to 10 examples, such as the duplicated keys and how often each appears, so the user can see what's wrong.

## 5. Run and save

- **Read-only queries only.** A check never uses `DELETE`, `UPDATE`, `INSERT`, `MERGE`, `DROP`, `TRUNCATE`, `ALTER` or `CREATE OR REPLACE`. If you need a table to compare with, use a `WITH` clause, not a new table. D7 builds models in your own development target, never in production.
- **Save each query and its result** in the task folder, numbered in the order you ran them: `q/01-d1-fct_orders.sql` and `q/01-d1-fct_orders.csv`. If the runner prints a table rather than CSV, save what it printed as `.txt`.
- **Put the exact command in the Check cell,** in backticks, such as `` `duckdb -readonly -csv dev.duckdb -c "SELECT COUNT(*) AS row_count FROM fct_orders"` ``. In Claude Code, Exhibit compares it with the commands that really ran.
- **Read the result** before you write the row. A query that ran isn't a query that passed.
- **Keep data out of the evidence.** Save counts, sums and keys, not names, emails or other columns about people. Never put a password in a command: use the runner's own profile or an environment variable.

## 6. Write the rows

| Situation | Result |
|---|---|
| The check ran and proves the criterion | `PASS`, with the numbers in the Proof cell |
| The check ran and doesn't | `FAIL` |
| No access to the database in this session | `UNVERIFIED (no warehouse access in this session)` |
| The key isn't known and you can't ask | `UNVERIFIED (key unknown)`, for D2, D3 and D4 |
| A new table, with no baseline | D1 records the new count with `baseline: none (new model)`, and can still `PASS` |

Example rows:

```
| 1 | fct_orders row count matches the baseline | `dbt show --inline "select count(*) as row_count from {{ ref('fct_orders') }}"` | PASS | 1,204 → 1,204 · q/01-d1-fct_orders.txt |
| 2 | order_id is unique in fct_orders | `dbt show --inline "select count(*) as row_count, count(distinct order_id) as distinct_keys from {{ ref('fct_orders') }}"` | FAIL | 1,251 rows, 1,204 keys: 47 orders appear twice · q/02-d2-fct_orders.txt |
```

## 7. Big tables

Counts and key-only queries are cheap even on large tables, so run them in full. Don't use a sample or an approximate count for a `PASS`. If comparing keys in full is too slow or costs too much, compare a hash of each side instead, as the SQL guides show, and say so in the Proof cell. If even that's too much, ask the user before running it, and mark the row `UNVERIFIED (too large to check here)` if they say no.
