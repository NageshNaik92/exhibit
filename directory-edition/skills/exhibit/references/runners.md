# Running queries

Use the project's own way of running queries: the tool and the sign-in it already uses. Take the first that works below. Don't add a database tool, or change a connection or profile, without asking.

| Order | When | Use |
|---|---|---|
| 1 | There's a `dbt_project.yml` | dbt's show command, with `{{ ref('fct_orders') }}` for a table |
| 2 | Snowflake | The project's Snowflake tool |
| 3 | A `.duckdb` file | The DuckDB tool, with the file opened read-only |
| 4 | Postgres or Redshift | The project's Postgres tool |
| 5 | BigQuery | The project's BigQuery tool, in standard SQL |
| 6 | A `.sqlite` or `.db` file | The SQLite tool, with the file opened read-only |
| 7 | SQL Server, Azure SQL, Synapse or Fabric | The project's SQL Server tool |
| 8 | MySQL or MariaDB | The project's MySQL or MariaDB tool |
| 9 | Oracle | The project's SQL*Plus or SQLcl, with a query file from `q/` |
| 10 | Databricks | The project's Databricks SQL tool |
| 11 | Another database tool you have | That tool. Save what it returns in `q/` yourself |
| 12 | None of these | Mark the rows `UNVERIFIED (no warehouse access in this session)` |

Every query only reads. The SQL guide for each database says how to keep its session read-only and how to sign in. Ask for CSV output with a header where the tool allows it.

If there's no query tool but the project already has a database driver, a short script in the task folder that only reads is fine. Save the script with its output.

## dbt

- dbt's show command needs dbt 1.5 or later. If it can't run an inline query, use the warehouse's own tool.
- It runs your query in the project's target. Use the development target, never production.
- It prints a table, so save its output as `.txt`.
- D7: build and test the models you changed and everything after them (`fct_orders+`), or every changed model if the project keeps the state of production. Record the summary line, such as `Done. PASS=14 WARN=0 ERROR=0 SKIP=0 TOTAL=14`, in the Proof cell.

## Save the result

Save the output under the query's file name, such as `q/01-d1-fct_orders.csv`, and put the command that produced it in the Check cell.

If a query fails, save the error too, fix the query and run it again. A query that failed is never a `PASS`.

## Signing in

Connect the way the project already does, through its dbt profile or its database tool's own sign-in. Never type a sign-in value into a command, a query file or the evidence. If you can't connect, ask the user to set up access, and mark the rows `UNVERIFIED (no warehouse access in this session)` meanwhile.
