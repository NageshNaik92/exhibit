# BigQuery

Run it with the project's own BigQuery tool, in standard SQL, with the output as CSV. Use its dry run first to see how many bytes it would read: queries are charged by bytes read, so check only the key and the columns you need. Use an account that can only read, if there is one. Name tables in full, in backticks, as `` `project.dataset.table` ``.

```sql
-- D1 row count
SELECT COUNT(*) AS row_count FROM `shop.dev.fct_orders`
```

```sql
-- D2 key is unique
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM `shop.dev.fct_orders`
```

```sql
-- D2 examples of duplicated keys
SELECT order_id, COUNT(*) AS times FROM `shop.dev.fct_orders` GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY times DESC LIMIT 10
```

```sql
-- D3 key is never null
SELECT COUNT(*) AS null_keys FROM `shop.dev.fct_orders` WHERE order_id IS NULL
```

```sql
-- D4 both directions in one query
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM `shop.dev.stg_orders` EXCEPT DISTINCT SELECT order_id FROM `shop.dev.fct_orders`)) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM `shop.dev.fct_orders` EXCEPT DISTINCT SELECT order_id FROM `shop.dev.stg_orders`)) AS extra_keys
```

BigQuery needs `EXCEPT DISTINCT`. A plain `EXCEPT` is an error.

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM `shop.dev.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name = 'fct_orders' ORDER BY ordinal_position
```

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM `shop.dev.fct_orders`
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM `shop.dev.fct_orders`
```

**D7:** dbt build for the changed models and everything after them (`fct_orders+`), against your development target.

**Never use `APPROX_COUNT_DISTINCT` for D2.** It's an estimate, so it can't prove that keys are unique. `COUNT(DISTINCT)` is exact.

**Hash instead of keys,** for big tables: ``SELECT BIT_XOR(FARM_FINGERPRINT(CAST(order_id AS STRING))) AS key_hash, COUNT(*) AS row_count FROM `shop.dev.fct_orders` ``, run on both sides.

**No baseline?** Time travel can show the table as it was in the last 7 days, or less if the dataset is set shorter:

```sql
-- D1 baseline from one hour ago
SELECT COUNT(*) AS row_count FROM `shop.dev.fct_orders` FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
```

Write `Baselines: from time travel, 1 hour before the change` so the reader knows.
