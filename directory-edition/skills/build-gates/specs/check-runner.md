# The check runner: run a read-only check and save its output

**The command** `run <name> -- <command>` runs a check from the repo root and saves its output with the exit code in the newest task folder, so the evidence can cite it and the [stop gate](stop-gate.md#5-a-task-folders-problems-in-order) can tell it ran. Add `--before` for a baseline, and `--again` to run it even when nothing has changed.

## Steps

1. **Refuse** a command that would change or delete data (below): print `Exhibit doesn't run this, because it <why>. Checks must only read. If it's safe, the user can run it by hand.` and exit 3. It's a safety net, not a sandbox: a script can still do anything, so checks on real data should use a login that can only read.
2. Find the newest task folder; if there's none, say so and exit 1. Make its `logs/`.
3. `slug` is the name in lowercase, each run of other characters made `-`, no `-` at either end (`check` if empty). The log is `logs/NN-<slug>.log`, where NN is one more than the highest number any file in `logs/` starts with, two digits; a baseline is `logs/00-<slug>.log`. Take the number and create the empty file while holding a lock, so checks run at the same time each get their own.
4. **Skip it if nothing changed** (below), unless it's a baseline or `--again` was given.
5. Run it through the system's shell, from the repo root, for at most 900 seconds. Mask the output.
6. Write the log: `$ <masked command>`, the output, then `exit code: <n>`, or `stopped after 900 seconds`.
7. Print the last 40 lines (with `... <n> lines before these are in the file` first if there were more), the exit-code line, and `Saved: logs/<file>`. Exit with the command's exit code, or 1 if it was stopped.

## Skipping a check when nothing changed

Exact facts only. After a check that finishes (not a baseline), record in `logs/.unchanged.json` the log's name and the **state**: the [fingerprint](fingerprint.md) computed with these paths left out as well: the evidence folder, `docs/testing/rounds/` and any built documents. The newest earlier run of the same masked command (not a baseline) can be given instead of running again only if all hold:
- it finished, and its recorded state equals the state now;
- the command doesn't talk to a database (`DATABASE`), because a database can change while no file does;
- a ledger exists, and no ledger line from 2 seconds before that run onwards has `changes_files` true outside the evidence folder. Without a ledger, nothing records what ran, so nothing is skipped.

Then print `Not run again: nothing has changed since it ran. To run it anyway, add --again.`, its result line if any, `exit code: <n>` and `Saved: logs/<file>`, and exit with its exit code.

```text
DATABASE (IGNORECASE):  (?<![\w.-])(dbt|psql|snowsql|snow|bq|sqlcmd|mysql|mariadb|duckdb|sqlite3|databricks|spark-sql|clickhouse(-client)?|trino|presto|beeline|sqlplus|sqlite-utils|usql)(?![\w-])
```

## Commands that would change or delete data

Check the command in lowercase against `COMMANDS`, quotes included, so `bash -c "rm -rf x"` is caught; the first match gives the reason. If none matches: a search (`SEARCHES`) is fine. Otherwise check for [SQL that writes](#sql-that-writes) in the command with its quoted arguments removed, and in each quoted argument on its own (quotes around an argument belong to the shell, as in `psql -c 'DROP TABLE t'`). If the command runs code with `-c` or `-e` (`RUNS_CODE`), also check those parts with their quote marks turned into spaces. Last, unless it starts with `dbt`, `cat`, `type`, `less`, `head`, `tail`, `wc`, `git`, `diff` or `sqlfluff`, read each `.sql` file it names (`SQL_FILE`, from the root) and give `<why> (in <file>)` if one writes.

~~~text
START:  (?:^|[;&|("']\s*|(?:^|\s)(?:sudo|cmd\s+/c|bash\s+-c|sh\s+-c)\s+["']?)
NET:    curl, wget, https?, invoke-restmethod, invoke-webrequest, irm, iwr
GIT:    \bgit\s+(?:(?:-c|--git-dir|--work-tree|--namespace|--config-env)\s+(?:"[^"]*"|'[^']*'|[^\s"']\S*)\s+|-(?!(?:c|-git-dir|-work-tree|-namespace|-config-env)\s)\S+\s+)*

COMMANDS, in order, as  pattern => reason:
(?<![\w.-])(rm|rmdir|shred|unlink|rimraf|srm)(?=\s)  => deletes files
START(del|erase|rd)(?=\s)  => deletes files
\b(remove-item|clear-content|clear-item)\b  => deletes files
START(mkfs(\.\w+)?|format|diskpart|fdisk)(?=\s)  => erases a disk
(?<![\w.-])dd\s+[^\n]*\bof=  => overwrites a disk or file
GITpush\b  => publishes to a remote
GITreset\s+[^\n;&|]*--hard\b  => discards changes
GITclean\s+[^\n;&|]*-\w*f  => deletes untracked files
GIT(checkout|restore)(?=\s)[^\n;&|]*(\s--\s|\s\.(?=[\s"';&|)]|$))  => discards changes
GITstash\b(?!\s+(list|show)\b)  => moves or deletes uncommitted changes
\bfind\s[^\n;&|]*\s-delete\b  => deletes files
\b(shutil\.rmtree|os\.(remove|unlink|rmdir|removedirs)|fs\.(rm|rmdir|unlink)(sync)?)\s*\(  => deletes files
\.unlink\s*\(  => deletes files
\b(NET|gh\s+api)\s[^\n;&|]*(-x\s*|--request[\s=]+|--method[\s=]+|-method\s+)["']?delete\b  => sends a delete request
\bhttps?\s+(-\S+\s+)*delete\s  => sends a delete request
\bgh\s+(release|repo|issue|run|secret|variable|cache|gist|label)\s+delete\b  => deletes something on GitHub
\bgh\s+(release\s+create|pr\s+merge)\b  => publishes to GitHub
\b(aws|gcloud|az)\s[^\n;&|]*\sdelete(-[\w-]+)?\b  => deletes cloud resources
GITbranch\s+([^\n;&|]*\s)?(-d|--delete)\b  => deletes a branch
--full-refresh\b  => rebuilds tables from scratch
\bdbt\s+run-operation\b  => runs a macro that may change the warehouse
\b(npm|pnpm|yarn|twine|cargo|gem|poetry)\s+publish\b  => publishes a package
\bterraform\s+(apply|destroy)\b  => changes infrastructure
\bkubectl\s+(delete|apply|replace|drain)\b  => changes a cluster
\bdocker\s+(rm|rmi|system\s+prune|volume\s+(rm|prune)|image\s+prune)\b  => deletes containers or images
(?<![\w.-])(dropdb|dropuser)(?=\s)  => drops a database

SEARCHES (IGNORECASE):  \s*(grep|egrep|rg|git\s+grep|findstr|select-string)\s[^|;&]*$      must match from the start
RUNS_CODE (IGNORECASE, DOTALL):  \b(python[\d.]*|py|node|ruby|perl)(\.exe)?["']?\s(.*\s)?(-c|-e)\s
ARGUMENT (DOTALL):  '([^']*)'|"((?:\\.|[^"\\])*)"
SQL_FILE (IGNORECASE):  [^\s"'=<>|;&]+\.sql\b
~~~

Every pattern here is matched against the lowercased command, so the branch rule's `-d` refuses `git branch -d` and `git branch -D` alike. `GIT` is `git` and any options before its subcommand, including those that take a value, such as `-C <path>`, so `git -C repo push` is refused too. `NET` is its comma-separated words, the tools that send web requests, joined with `|` into one alternation. Each option can be read only one way, so a long or odd command can't make the match slow.

## SQL that writes

Remove `--` comments and `/* */` comments, replace each single-quoted string (with `''` inside it) by `''`, and lowercase it. The first match gives the reason:

```text
\bdrop\s+(table|view|schema|database|index|materialized|stage|function|procedure|sequence)\b  => drops a database object
\btruncate\b  => empties a table
\bdelete\s+from\b  => deletes rows
\bupdate\s+[\w."`\[\]]+\s+set\b  => changes rows
\binsert\s+(into|overwrite)\b  => adds rows
\bmerge\s+into\b  => changes rows
\balter\s+(table|view|schema|database|index|session)\b  => changes a database object
\bcreate\s+(or\s+replace\s+)?(temp(orary)?\s+|transient\s+)?(table|view|schema|database|index|stage)\b  => creates a database object
\b(grant|revoke)\s+\w  => changes permissions
\bcopy\s+into\b  => loads data
\bvacuum\b  => rewrites a table
```

## Masking

Replace known secrets, then the values in places where passwords go, then the team's `mask:` patterns from `exhibit.yml`, with `[masked]` (a team pattern that isn't a valid regular expression is skipped). Masking twice changes nothing. The ledger masks commands the same way. A file that holds one of the `SECRETS` is a problem in the [evidence check](evidence-check.md); a value in a `PLACES` spot isn't, because it may be an example.

```text
SECRETS, as  pattern => kind:
-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----.*?(?:-----END (?:[A-Z]+ )*PRIVATE KEY-----|\Z)   (DOTALL)  => a private key
\b(?:AKIA|ASIA)[0-9A-Z]{16}\b  => an AWS access key
\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}\b  => a GitHub token
\bsk-ant-[A-Za-z0-9_-]{20,}  => an Anthropic API key
\bxox[abprs]-[A-Za-z0-9-]{10,}  => a Slack token
\bglpat-[A-Za-z0-9_-]{20,}  => a GitLab token
\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{24,}  => a Stripe key
\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])|\bGOCSPX-[0-9A-Za-z_-]{20,}  => a Google key

PLACES (keep group 1, mask the rest of the match):
(\b[a-z][a-z0-9+.-]*://[^\s:/@"']*:)(?!\[masked\])[^\s/@"']+(?=@)   (IGNORECASE)
(\b(?:[A-Z0-9_]*(?:PASSWORD|PASSWD|PASSPHRASE)|MYSQL_PWD|SNOWSQL_PWD)\s?=\s?)(?!\[masked\])(?:"[^"\n]+"|'[^'\n]+'|[^\s"';&|]+)
(\bBearer\s+)[A-Za-z0-9._~+/=-]{16,}   (IGNORECASE)
```

## Conformance

### Refusal cases

| Command | Refused? |
|---|---|
| `psql -c 'DROP TABLE orders'` | yes |
| `snowsql -q 'delete from orders'` | yes |
| `find . -name '*.csv' -delete` | yes |
| `git checkout .` | yes |
| `git restore .` | yes |
| `git branch -D old-work` | yes |
| `git branch -d old-work` | yes |
| `git branch --delete old-work` | yes |
| `git branch feature-d` | no |
| `git branch --list` | no |
| `git -C repo branch -D old-work` | yes |
| `git -C "my repo" push` | yes |
| `git -c core.pager=cat --git-dir .git reset --hard` | yes |
| `git -C repo status` | no |
| `git -c color.ui=never log --oneline` | no |
| `git stash` | yes |
| `gh release delete v1` | yes |
| `gh api -X DELETE repos/a/b` | yes |
| `python -c "import shutil; shutil.rmtree('x')"` | yes |
| `python -c "cur.execute('drop table t')"` | yes |
| `bash -c "find . -delete"` | yes |
| `psql -c "select 1" -c 'truncate orders'` | yes |
| `psql -c 'select count(*) from orders'` | no |
| `find . -name '*.sql'` | no |
| `git stash list` | no |
| `git checkout main` | no |
| `gh release view v1` | no |
| `grep -rn 'drop table' models` | no |
| `rg "delete from" .` | no |
| `python -c "print('updated')"` | no |
| `duckdb x.db -c "select * from t where note = 'drop table x'"` | no |
| `dbt show --inline "select * from {{ ref('t') }} where s = 'delete from x'"` | no |
| `aws s3 ls` | no |
| `python -m unittest tests.test_delete` | no |
| `npm test -- --grep 'delete button'` | no |

### Masking cases

| Text | After masking |
|---|---|
| `postgres://ann:YOUR_PASSWORD@db.local/shop` | `postgres://ann:[masked]@db.local/shop` |
| `PGPASSWORD=YOUR_PASSWORD psql -c x` | `PGPASSWORD=[masked] psql -c x` |
| `Authorization: Bearer abcdef0123456789abcdef` | `Authorization: Bearer [masked]` |
| `select count(*) from orders` | `select count(*) from orders` |

### Behaviour cases

| Given | Then |
|---|---|
| `run tests -- npm test` in a task | `logs/01-tests.log` starting `$ npm test`, ending `exit code: 0` |
| A second check | `logs/02-...` |
| The same check again, nothing changed, a ledger exists | `Not run again...`, the saved exit code |
| The same, with `--again` | It runs |
| The same, after an edit | It runs |
| A `dbt test` check, nothing changed | It runs: databases can change while files don't |
| `--before` | `logs/00-<name>.log`; never skipped |
| A refused command | Exit 3; nothing saved |
| No task folder | Exit 1, says so |
