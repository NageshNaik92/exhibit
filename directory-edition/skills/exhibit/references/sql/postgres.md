# Postgres

Run it with the project's own Postgres tool, connected the way the project already connects, never with a sign-in value typed into the command, and with the output as CSV. Start every query with `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;`, so the check can't change anything.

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
SELECT order_id, COUNT(*) AS times FROM analytics.fct_orders GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC LIMIT 10
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM analytics.fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.stg_orders EXCEPT SELECT order_id FROM analytics.fct_orders) AS m) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.fct_orders EXCEPT SELECT order_id FROM analytics.stg_orders) AS e) AS extra_keys
```

Postgres needs a name after every subquery in `FROM`, like `AS m` here.

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM information_schema.columns
WHERE table_schema = 'analytics' AND table_name = 'fct_orders' ORDER BY ordinal_position
```

In psql, `\d analytics.fct_orders` shows the same list.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM analytics.fct_orders
```

**D7:** dbt build for the changed models and everything after them (`fct_orders+`), against your development target.

**Hash instead of keys,** for big tables: `SELECT md5(string_agg(order_id::text, ',' ORDER BY order_id)) AS key_hash, COUNT(*) AS row_count FROM analytics.fct_orders`, run on both sides.

**No baseline?** Postgres keeps no history of a table. Use a backup or a copy in another environment, read-only, and say which in the `Baselines:` line.
