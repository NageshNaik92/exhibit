# Snowflake

Run it with the project's own Snowflake tool, signed in the way the project already signs in, with the output as CSV with a header. Use a role that can only read, if there is one. Name tables in full, as `database.schema.table`, so the check reads the table you changed.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM analytics.dev.fct_orders
```

```sql
-- D2 key is unique
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM analytics.dev.fct_orders
```

```sql
-- D2 examples of duplicated keys
SELECT order_id, COUNT(*) AS times FROM analytics.dev.fct_orders GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC LIMIT 10
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM analytics.dev.fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.dev.stg_orders EXCEPT SELECT order_id FROM analytics.dev.fct_orders)) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.dev.fct_orders EXCEPT SELECT order_id FROM analytics.dev.stg_orders)) AS extra_keys
```

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM analytics.information_schema.columns
WHERE table_schema = 'DEV' AND table_name = 'FCT_ORDERS' ORDER BY ordinal_position
```

Names in `information_schema` are stored in capitals unless they were created in quotes. `DESCRIBE TABLE analytics.dev.fct_orders` shows the same list.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM analytics.dev.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM analytics.dev.fct_orders
```

**D7:** dbt build for the changed models and everything after them (`fct_orders+`), against your development target.

**Hash instead of keys,** for big tables: `SELECT HASH_AGG(order_id) AS key_hash, COUNT(*) AS row_count FROM analytics.dev.fct_orders`, run on both sides. `HASH_AGG` ignores row order, so equal results mean the same keys, almost certainly.

**No baseline?** Time Travel can show the table as it was, within its retention period, usually 1 day:

```sql
-- D1 baseline from one hour ago
SELECT COUNT(*) AS row_count FROM analytics.dev.fct_orders AT(OFFSET => -3600)
```

Write `Baselines: from Time Travel, 1 hour before the change` so the reader knows. If the table was dropped or replaced since, Time Travel shows only the new one, so write why the baseline is unavailable instead.

**Cost:** every query uses the warehouse. Keep checks to counts and keys, and use an extra-small warehouse if you can choose.
