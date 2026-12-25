# SQL Server

Also Azure SQL, Azure Synapse and Microsoft Fabric. Run it with the project's own SQL Server tool, signed in with your Windows account or Microsoft Entra ID, never with a sign-in value typed into the command. Make sure a failed query returns an error code, and save the output as CSV. Use a login that can only read, if there is one.

Use `COUNT_BIG`, not `COUNT`: `COUNT` fails on a table with more than about 2.1 billion rows.

```sql
-- D1 row count
SELECT COUNT_BIG(*) AS row_count FROM analytics.fct_orders
```

```sql
-- D2 key is unique
SELECT COUNT_BIG(*) AS row_count, COUNT_BIG(DISTINCT order_id) AS distinct_keys FROM analytics.fct_orders
```

```sql
-- D2 examples of duplicated keys
SELECT TOP 10 order_id, COUNT_BIG(*) AS times FROM analytics.fct_orders GROUP BY order_id HAVING COUNT_BIG(*) > 1 ORDER BY times DESC
```

SQL Server has no `LIMIT`. Use `TOP 10` after `SELECT`.

```sql
-- D3 key is never null
SELECT COUNT_BIG(*) AS null_keys FROM analytics.fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT_BIG(*) FROM (SELECT order_id FROM analytics.stg_orders EXCEPT SELECT order_id FROM analytics.fct_orders) m) AS missing_keys,
  (SELECT COUNT_BIG(*) FROM (SELECT order_id FROM analytics.fct_orders EXCEPT SELECT order_id FROM analytics.stg_orders) e) AS extra_keys
```

```sql
-- D5 columns and types, in order
SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'analytics' AND TABLE_NAME = 'fct_orders' ORDER BY ORDINAL_POSITION
```

```sql
-- D6 nulls in each changed column
SELECT COUNT_BIG(*) - COUNT_BIG(discount) AS discount_nulls FROM analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(CAST(amount AS DECIMAL(38, 2))) AS total FROM analytics.fct_orders
```

The `CAST` stops a large total from overflowing.

**D7:** dbt build for the changed models and everything after them (`fct_orders+`) with the `dbt-sqlserver` or `dbt-fabric` adapter, against your development target.

**Hash instead of keys,** for big tables: `SELECT CHECKSUM_AGG(CHECKSUM(order_id)) AS key_hash, COUNT_BIG(*) AS row_count FROM analytics.fct_orders`, run on both sides. Different results prove the keys differ. Equal results make it very likely they're the same, so say it's a hash comparison in the Proof cell.

**No baseline?** If the table is system-versioned (a temporal table), it can show itself as it was. The time is in UTC:

```sql
-- D1 baseline from a time before the change
SELECT COUNT_BIG(*) AS row_count FROM analytics.fct_orders FOR SYSTEM_TIME AS OF '2026-12-16T05:00:00'
```

Otherwise use a backup or a database snapshot that someone else made, and say which in the `Baselines:` line.
