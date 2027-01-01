# The team's settings: exhibit.yml

`exhibit.yml` at the repo root, or `exhibit.json` with the same shape, holds the team's rules. Read it at the start of every task that changes files, and follow it. Where it says nothing, use the defaults in the other guides. Run `exhibit.py config` to check it: a file with a problem is ignored until it's fixed, so tell the user what the command reports.

**These are the team's rules, not yours.** Change the file only when the user asks you to. Never change it to get past a check or the stop gate. If you do edit it, the gate keeps its default rules for the rest of the session.

| Setting | What you do |
|---|---|
| `evidence_dir` | Put the task folders here instead of `.evidence/`. Every path in the other guides that starts with `.evidence/` starts here instead |
| `commit_evidence` | `true`: the team shares task folders through Git, so keep anything private out of them. Raw logs and the ledger are never shared |
| `data.runner` | Run queries with this runner. `auto` means choose as [runners.md](runners.md) says |
| `data.dbt_select` | The selector for D7, such as `state:modified+`. If dbt says it needs state that isn't there, use `<model>+` and say so |
| `data.defaults.row_count_change` | `report`: any change in D1 is explained. `must_equal`: any change is a `FAIL`. A number, such as `5`: up to that percentage passes without explaining |
| `data.defaults.key_unique`, `key_not_null` | `false` leaves out D2 or D3. Say in the criteria that the team's settings leave it out |
| `data.defaults.measure_checksum` | `true` adds D8 for each numeric measure the change touches |
| `data.keys` | The key of each table. Use it, even if you'd have chosen another |
| `data.reconcile` | For each table listed, run D4 against `against`, on `key`. `tolerance` is how many keys may be missing or extra on each side and still `PASS` |
| `data.never_done_if` | Each rule is its own criterion, and the task can't be done while it fails. `nulls_in: [customer_id]`: that column has no nulls in any table you changed that has it. `duplicate_keys_in: [fct_orders.order_id]`: that column has no duplicates in that table |
| `ui.base_url` | The address of the running app. `auto` means find it as [ui-checks.md](ui-checks.md) says |
| `ui.tool` | How to take screenshots: `exhibit`, `playwright` or `browser-mcp`. `auto` means the first that works |
| `ui.viewports` | Take each screenshot at every size listed: `desktop`, `mobile` or both |
| `code.test_cmd`, `code.build_cmd` | The commands that test and build the project. Run them as part of your checks. `auto` means find them in the project |
| `shell` | `bash` or `powershell`: where `exhibit.py` runs checks and test cases. Without it, they run in cmd.exe on Windows and sh elsewhere, and verify warns about a program path with `/`, which cmd.exe can't start. Write checks for that shell |
| `reuse` | Checks that `exhibit.py verify` gives again instead of running, while nothing they read has changed. Each entry is `check:`, the command as `CRITERIA.md` writes it, and `reads:`, the files it reads, such as `[web/**, package.json]`. A check that passed isn't run again while none of those files, nor PATH, has changed and no command that changes files has run. A criterion can say the same with `test [reads: src/**]:`; this list wins where both do. Don't add entries yourself: it's the team's list |
| `documents` | `false` turns the project documents off: `start`, `init` and `verify` make and update nothing in `docs/`, no test cases are added, and the stop gate doesn't check them. Leave the Test round and Documents updated lines out of your final message. The checks, the evidence and the gate work as before. `exhibit.py docs` still works when asked |
| `mask` | Regular expressions for private values, such as customer emails. `exhibit.py run` replaces them with `[masked]` in what it saves and shows. Keep these values out of every other file too |
| `skills.verify`, `skills.ui`, `skills.data` | The skill to use for running the app or tests, for screenshots, or for data checks, if it's in your session. `exhibit`: always Exhibit's own guide. Left out: Exhibit's own guide, unless `exhibit.py start` names a tested one. Exhibit's rules for proof don't change. One person can choose differently in `exhibit.local.yml`, which holds only `skills:` and stays out of Git |
| `limits.same_failure` | The same command failing this many times in a row, with no file changed in between, stops the turn (Claude Code). It also warns when a file goes back to an earlier version twice in one request. Default 5; 0 turns both off |
| `rounds.keep` | How many of each person's test rounds to keep in `docs/testing/rounds/<person>/`. Older ones are deleted when a new round is saved, except a round that still holds a test case's latest result. Default 5. 0 keeps them all |
| `rounds.parallel` | How many test commands a round, and `exhibit.py verify`, run at once. One that fails is run again on its own and that result counts, so tests that get in each other's way never show as failed. Commands that talk to a database run one at a time. Default 4. 1 runs everything one after another |
| `limits.tool_calls` | After this many commands and edits in one request, you're told to stop and report. Default 400, above the busiest real request measured (294). 0 is no limit |
| `limits.tokens` | After about this many new tokens in one request, you and the user are told. Nothing stops. Default 0, no limit |
| `gate.mode`, `gate.max_blocks_per_request` | How the stop gate treats you in Claude Code. They change nothing about how you work: prove everything either way |

A setting the table doesn't list may be for a newer version of Exhibit. Leave it alone, and mention it to the user once.
