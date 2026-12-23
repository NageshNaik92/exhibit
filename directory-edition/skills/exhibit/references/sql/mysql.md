# MySQL and MariaDB

Run it with `mysql --batch -e "SET SESSION TRANSACTION READ ONLY; <query>"`, or `mariadb` with the same options. The first statement makes sure the check can't change anything. `--batch` prints tab-separated columns with a header, so save the output as `.txt`. Keep the sign-in in `~/.my.cnf` or a file given with `--defaults-extra-file`. Never use `-p` with a password.

In MySQL, a schema is the same thing as a database, so `analytics.fct_orders` is table `fct_orders` in database `analytics`.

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

**D4** depends on the version. Run `SELECT VERSION()` first. MySQL 8.0.31 or later, and MariaDB 10.3 or later, have `EXCEPT`:

```sql
-- D4 both directions, with EXCEPT
SELECT
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.stg_orders EXCEPT SELECT order_id FROM analytics.fct_orders) m) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT order_id FROM analytics.fct_orders EXCEPT SELECT order_id FROM analytics.stg_orders) e) AS extra_keys
```

Older versions don't, so compare the keys with `NOT EXISTS` instead:

```sql
-- D4 both directions, without EXCEPT
SELECT
  (SELECT COUNT(*) FROM (SELECT DISTINCT order_id FROM analytics.stg_orders) s
   WHERE NOT EXISTS (SELECT 1 FROM analytics.fct_orders f WHERE f.order_id = s.order_id)) AS missing_keys,
  (SELECT COUNT(*) FROM (SELECT DISTINCT order_id FROM analytics.fct_orders) f
   WHERE NOT EXISTS (SELECT 1 FROM analytics.stg_orders s WHERE s.order_id = f.order_id)) AS extra_keys
```

A null key never matches with `NOT EXISTS`, so it's counted as missing or extra. D3 tells you whether there is one. For a key of several columns, match each column: `WHERE f.order_id = s.order_id AND f.line = s.line`.

```sql
-- D5 columns and types, in order
SELECT column_name, data_type FROM information_schema.columns
WHERE table_schema = 'analytics' AND table_name = 'fct_orders' ORDER BY ordinal_position
```

```sql
-- D6 nulls in each changed column
SELECT COUNT(*) - COUNT(discount) AS discount_nulls FROM analytics.fct_orders
```

```sql
-- D8 measure checksum
SELECT SUM(amount) AS total FROM analytics.fct_orders
```

**D7:** `dbt build --select fct_orders+` with the `dbt-mysql` or `dbt-mariadb` adapter, against your development target.

**Hash instead of keys,** for big tables: `SELECT BIT_XOR(CRC32(order_id)) AS key_hash, COUNT(*) AS row_count FROM analytics.fct_orders`, run on both sides. Different results prove the keys differ. Equal results make it likely they're the same, so say it's a hash comparison in the Proof cell.

**No baseline?** MySQL keeps no history of a table. Use a backup or a replica that hasn't caught up with the change yet, read-only, and say which in the `Baselines:` line.
