# Amazon Redshift

Redshift accepts Postgres connections, so run it with `psql -X --csv -h <cluster endpoint> -p 5439 -d <database> -c "<query>"`. Sign in with `~/.pgpass`, or with temporary credentials from `aws redshift get-cluster-credentials`, never a password in the command. Use a user that can only read, if there is one. `--csv` needs psql 12 or later on your computer.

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
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.stg_orders EXCEPT SELECT order_id FROM analytics.fct_orders) m) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.fct_orders EXCEPT SELECT order_id FROM analytics.stg_orders) e) AS extra_keys
```

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM svv_columns
WHERE table_schema = 'analytics' AND table_name = 'fct_orders' ORDER BY ordinal_position
```

`svv_columns` also lists external tables and views, which `information_schema.columns` can miss.

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM analytics.fct_orders
```

Redshift doesn't enforce primary keys or unique constraints: it records them but allows duplicates. So a declared key is the right one to check, but never a reason to skip D2.

**D7:** `dbt build --select fct_orders+` with the `dbt-redshift` adapter, against your development target.

**Hash instead of keys,** for big tables: `SELECT SUM(CAST(CHECKSUM(order_id) AS DECIMAL(38, 0))) AS key_hash, COUNT(*) AS row_count FROM analytics.fct_orders`, run on both sides. Different results prove the keys differ. Equal results make it likely they're the same, so say it's a hash comparison in the Proof cell.

**No baseline?** Redshift can't show a table as it was. A snapshot can be restored to a new table, but that changes the cluster, so ask the user to do it rather than doing it yourself. Otherwise say why the baseline is unavailable in the `Baselines:` line.
