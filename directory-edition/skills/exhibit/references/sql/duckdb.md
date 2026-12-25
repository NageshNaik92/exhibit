# DuckDB

Run it with the project's DuckDB tool, with the database file opened read-only and the output as CSV. Opening it read-only makes sure a check can't change anything. Close any other program that has the file open for writing first, or DuckDB will refuse to open it.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM fct_orders
```

```sql
-- D2 key is unique
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM fct_orders
```

```sql
-- D2 examples of duplicated keys
SELECT order_id, COUNT(*) AS times FROM fct_orders GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC LIMIT 10
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM stg_orders EXCEPT SELECT order_id FROM fct_orders)) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM fct_orders EXCEPT SELECT order_id FROM stg_orders)) AS extra_keys
```

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM information_schema.columns
WHERE table_schema = 'main' AND table_name = 'fct_orders' ORDER BY ordinal_position
```

`DESCRIBE fct_orders` shows the same list.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM fct_orders
```

**D7:** dbt build for the changed models and everything after them (`fct_orders+`) with the `dbt-duckdb` adapter.

**Hash instead of keys,** for big tables: `SELECT bit_xor(hash(order_id)) AS key_hash, COUNT(*) AS row_count FROM fct_orders`, run on both sides. Equal hashes and counts mean the same keys, almost certainly.

**No baseline?** DuckDB keeps no history. If the file is in Git or backed up, open the old copy read-only with `ATTACH 'old.duckdb' AS old (READ_ONLY)` and query `old.fct_orders`.
