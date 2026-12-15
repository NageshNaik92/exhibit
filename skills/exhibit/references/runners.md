# Running queries

Use the first runner that works in this project. Don't install a database tool, or change a connection or profile, without asking.

| Order | When | Runner | Example |
|---|---|---|---|
| 1 | There's a `dbt_project.yml` | dbt | `dbt show --inline "select count(*) as row_count from {{ ref('fct_orders') }}" --limit 1000` |
| 2 | Snowflake, with the Snowflake CLI | `snow` | `snow sql -q "SELECT COUNT(*) AS row_count FROM analytics.dev.fct_orders"` |
| 3 | Snowflake, with SnowSQL | `snowsql` | `snowsql -q "SELECT COUNT(*) AS row_count FROM analytics.dev.fct_orders" -o output_format=csv -o header=true -o friendly=false -o timing=false` |
| 4 | A `.duckdb` file | `duckdb` | `duckdb -readonly -csv dev.duckdb -c "SELECT COUNT(*) AS row_count FROM fct_orders"` |
| 5 | Postgres or Redshift | `psql` | `psql -X --csv -c "SELECT COUNT(*) AS row_count FROM analytics.fct_orders"` |
| 6 | BigQuery | `bq` | ``bq query --use_legacy_sql=false --format=csv "SELECT COUNT(*) AS row_count FROM `shop.dev.fct_orders`"`` |
| 7 | A `.sqlite` or `.db` file | `sqlite3` | `sqlite3 -readonly -csv -header dev.sqlite "SELECT COUNT(*) AS row_count FROM fct_orders"` |
| 8 | SQL Server, Azure SQL, Synapse or Fabric | `sqlcmd` | `sqlcmd -S sql01 -d analytics -E -b -W -s "," -Q "SELECT COUNT_BIG(*) AS row_count FROM analytics.fct_orders"` |
| 9 | MySQL | `mysql` | `mysql --batch -e "SET SESSION TRANSACTION READ ONLY; SELECT COUNT(*) AS row_count FROM analytics.fct_orders"` |
| 10 | MariaDB | `mariadb` | `mariadb --batch -e "SET SESSION TRANSACTION READ ONLY; SELECT COUNT(*) AS row_count FROM analytics.fct_orders"` |
| 11 | Oracle | `sqlplus` | `sqlplus -S -L /@analytics @q/01-d1-fct_orders.sql` |
| 12 | Databricks | `dbsqlcli` | `dbsqlcli -e "SELECT COUNT(*) AS row_count FROM main.analytics.fct_orders"` |
| 13 | A database tool you have, such as a database MCP server | That tool | Save what it returns in `q/` yourself |
| 14 | None of these | — | Mark the rows `UNVERIFIED (no warehouse access in this session)` |

The SQL guide for each database says how to sign in and how to keep the session read-only. For Oracle, SQLcl (`sql`) takes the same arguments as `sqlplus`, but Exhibit can't confirm that a `sql` command ran, so prefer `sqlplus` when both are installed.

If none of the tools is installed but the project already has a Python driver for its database, a short script in the task folder that only reads is fine. Save the script with its output.

## dbt

- `dbt show` needs dbt 1.5 or later. If `dbt show --help` doesn't list `--inline`, use the warehouse's own tool for queries.
- `dbt show` runs your query in the target from `profiles.yml`. Use your development target, never production: add `--target dev` if the default could be production.
- It prints a table, so save its output as `.txt`.
- D7: run `dbt build --select fct_orders+` for the models you changed and everything after them. If the project keeps the state of production, `--select state:modified+ --state <folder>` does the same for every changed model. Record the summary line, such as `Done. PASS=14 WARN=0 ERROR=0 SKIP=0 TOTAL=14`, in the Proof cell.

## Save the result

Write the output to the file the query is saved under, for example:

```
duckdb -readonly -csv dev.duckdb -c "SELECT COUNT(*) AS row_count FROM fct_orders" > q/01-d1-fct_orders.csv
```

Then put the same command, without `> q/…`, in the Check cell. In Claude Code, Exhibit checks that a command in the Check cell really ran after your last edit. A command that you only wrote down, or that ran before the last edit, stops you from finishing.

If a query fails, save the error too, fix the query and run it again. A query that failed is never a `PASS`.

## Credentials

Connect the way the project already does: dbt profiles, `~/.snowflake/config.toml`, `~/.pgpass`, environment variables or the cloud tool's own sign-in. Never type a password or key into a command, a query file or the evidence. If you can't connect without one, ask the user to set up access, and mark the rows `UNVERIFIED (no warehouse access in this session)` meanwhile.
