# The team's rules: exhibit.yml

`exhibit.yml` at the repo root, or `exhibit.json` with the same shape, holds the team's rules. Read it at the start of every task that changes files, and follow it. Where it says nothing, use the defaults in the other guides. If it can't be read, say so to the user and use the defaults.

**These are the team's rules, not yours.** Change the file only when the user asks you to. Never change it to get past a check.

| Setting | What you do |
|---|---|
| `evidence_dir` | Put the task folders here instead of `.evidence/`. Every path in the other guides that starts with `.evidence/` starts here instead |
| `commit_evidence` | `true`: the team shares task folders through Git, so keep anything private out of them. Raw logs are never shared |
| `data.runner` | Run queries with this runner. `auto` means choose as [runners.md](runners.md) says |
| `data.dbt_select` | The selector for D7, such as `state:modified+`. If dbt says it needs state that isn't there, use `<model>+` and say so |
| `data.defaults.row_count_change` | `report`: any change in D1 is explained. `must_equal`: any change is a `FAIL`. A number, such as `5`: up to that percentage passes without explaining |
| `data.defaults.key_unique`, `key_not_null` | `false` leaves out D2 or D3. Say in the criteria that the team's rules leave it out |
| `data.defaults.measure_checksum` | `true` adds D8 for each numeric measure the change touches |
| `data.keys` | The key of each table. Use it, even if you'd have chosen another |
| `data.reconcile` | For each table listed, run D4 against `against`, on `key`. `tolerance` is how many keys may be missing or extra on each side and still `PASS` |
| `data.never_done_if` | Each rule is its own criterion, and the task can't be done while it fails. `nulls_in: [customer_id]`: that column has no nulls in any table you changed that has it. `duplicate_keys_in: [fct_orders.order_id]`: that column has no duplicates in that table |
| `ui.base_url` | The address of the running app. `auto` means find it as [ui-checks.md](ui-checks.md) says |
| `ui.tool` | How to take screenshots: Playwright or a browser tool you have. `auto` means the first that works |
| `ui.viewports` | Take each screenshot at every size listed: `desktop`, `mobile` or both |
| `code.test_cmd`, `code.build_cmd` | The commands that test and build the project. Run them as part of your checks. `auto` means find them in the project |
| `reuse` | Checks you may give again instead of running, while nothing they read has changed. Each entry is `check:`, the command as `CRITERIA.md` writes it, and `reads:`, the files it reads. See the rule in [evidence-format.md](evidence-format.md). Don't add entries yourself: it's the team's list |
| `documents` | `false` turns the project documents off: create and update nothing in `docs/`. The criteria and the evidence are as before |
| `mask` | Regular expressions for private values, such as customer emails. Replace them with `[masked]` in anything you save, and keep these values out of every file |
| `limits`, `gate` | Not used by this edition. Leave them as they are |

A setting the table doesn't list may be for a newer version of Exhibit. Leave it alone, and mention it to the user once.
