# Oracle

Run a query file from `q/` with the project's own SQL*Plus or SQLcl, signed in through an Oracle wallet or the operating system, the way the project already signs in, never with a sign-in value typed into the command. Start each file so it can only read, and end it with `EXIT`:

```
SET MARKUP CSV ON
SET FEEDBACK OFF
SET TRANSACTION READ ONLY;
SELECT COUNT(*) AS row_count FROM analytics.fct_orders;
EXIT
```

`SET MARKUP CSV ON` needs SQL*Plus 12.2 or later. In Oracle, every statement in a file ends with `;`, and a `SELECT` needs a `FROM`: use `FROM dual` when there's no table.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM analytics.fct_orders
```

```sql
-- D2 key is unique
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM analytics.fct_orders
```

```sql
-- D2 examples of duplicated keys
SELECT order_id, COUNT(*) AS times FROM analytics.fct_orders GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC FETCH FIRST 10 ROWS ONLY
```

Oracle has no `LIMIT`. `FETCH FIRST` needs Oracle 12c or later.

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM analytics.fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.stg_orders MINUS SELECT order_id FROM analytics.fct_orders)) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.fct_orders MINUS SELECT order_id FROM analytics.stg_orders)) AS extra_keys
FROM dual
```

Oracle uses `MINUS` for what other databases call `EXCEPT`. Oracle 21c and later accept both. Never write `AS` before the name of a subquery or table: Oracle rejects it.

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM all_tab_columns
WHERE owner = 'ANALYTICS' AND table_name = 'FCT_ORDERS' ORDER BY column_id
```

Oracle stores names in capitals unless they were created in quotes. `DESCRIBE analytics.fct_orders` in SQL*Plus shows the same list.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM analytics.fct_orders
```

**D7:** dbt build for the changed models and everything after them (`fct_orders+`) with the `dbt-oracle` adapter, against your development target.

**Hash instead of keys,** for big tables: `SELECT SUM(ORA_HASH(order_id)) AS key_hash, COUNT(*) AS row_count FROM analytics.fct_orders`, run on both sides. Different results prove the keys differ. Equal results make it likely they're the same, so say it's a hash comparison in the Proof cell.

**No baseline?** A flashback query can show the table as it was, if you have the `FLASHBACK` privilege and the database still has the undo data, usually for a few hours:

```sql
-- D1 baseline from one hour ago
SELECT COUNT(*) AS row_count FROM analytics.fct_orders AS OF TIMESTAMP (SYSTIMESTAMP - INTERVAL '1' HOUR)
```

Write `Baselines: from a flashback query, 1 hour before the change` so the reader knows.
