# Databricks

Also Spark SQL. In a dbt project, use `dbt show`. Otherwise use the Databricks SQL CLI, `dbsqlcli -e "<query>"`, signed in through its settings file or the `DBSQLCLI_HOST_NAME`, `DBSQLCLI_HTTP_PATH` and `DBSQLCLI_ACCESS_TOKEN` environment variables, never a token in the command. Use a SQL warehouse and a user that can only read, if there is one.

You can't run a notebook from here. If the change is in a notebook and none of these tools is available, mark the rows `UNVERIFIED (no warehouse access in this session)` and say which queries the user should run.

Name tables in full, as `catalog.schema.table`.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM main.analytics.fct_orders
```

```sql
-- D2 key is unique
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM main.analytics.fct_orders
```

```sql
-- D2 examples of duplicated keys
SELECT order_id, COUNT(*) AS times FROM main.analytics.fct_orders GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC LIMIT 10
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM main.analytics.fct_orders WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM main.analytics.stg_orders EXCEPT SELECT order_id FROM main.analytics.fct_orders) m) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM main.analytics.fct_orders EXCEPT SELECT order_id FROM main.analytics.stg_orders) e) AS extra_keys
```

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM main.information_schema.columns
WHERE table_schema = 'analytics' AND table_name = 'fct_orders' ORDER BY ordinal_position
```

`information_schema` needs Unity Catalog. Without it, `DESCRIBE TABLE analytics.fct_orders` shows the same list.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM main.analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM main.analytics.fct_orders
```

Databricks records primary keys but doesn't enforce them, so always run D2.

**D7:** `dbt build --select fct_orders+` with the `dbt-databricks` adapter, against your development target.

**Hash instead of keys,** for big tables: `SELECT bit_xor(xxhash64(order_id)) AS key_hash, COUNT(*) AS row_count FROM main.analytics.fct_orders`, run on both sides. Equal hashes and counts mean the same keys, almost certainly.

**No baseline?** A Delta table keeps its earlier versions, usually for 7 days. Find the version from before the change, then query it:

```sql
-- D1 baseline: find the version before the change
DESCRIBE HISTORY main.analytics.fct_orders
```

```sql
-- D1 baseline from that version
SELECT COUNT(*) AS row_count FROM main.analytics.fct_orders VERSION AS OF 41
```

Write `Baselines: from Delta version 41, before the change` so the reader knows.
