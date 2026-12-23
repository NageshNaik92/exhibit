# The commit hooks: a quick check before each commit, every kept test before each push

Day to day, the exhibit skill checks only the change: the checks in the task's `CRITERIA.md`. These two Git hooks add the rest, in any agent or none, because Git runs them:

- **pre-commit** runs the `precommit` command: a quick check, with no tests run, that the agent's work has evidence.
- **pre-push** runs the `prepush` command: every kept test from every task. A person can also run `prepush` at any time, as the full check.

Neither changes anything outside the evidence folder. A person's own commits are never stopped: the commit check only acts on what the ledger shows the agent changing. `SKIP` below means: `To skip this once, add --no-verify to the git command.`

## Before a commit: `precommit`

Read `gate.mode` ([overview](overview.md#the-settings-it-reads)). Take the task folders that hold an `EVIDENCE.md`. In order:

1. **Evidence that matches.** If the [fingerprint](fingerprint.md) is available, look at the newest 5 of those folders. In the first whose evidence fingerprint [matches](fingerprint.md#matching) the current one:
   - if the [evidence check](evidence-check.md) finds problems, stop with `Exhibit: the evidence for these files, in <folder>, has a problem: <CODE>: <message>`;
   - if the verdict is `NOT DONE` or `BLOCKED`, stop with `Exhibit: the evidence for these files, in <folder>, says <verdict>.`;
   - otherwise print `Exhibit: these files match the evidence in <folder> (<verdict>).` and exit 0.
2. **Accepted.** If the fingerprint is available and a record in `docs/testing/accepted/` ([accept](accept.md)) has a fingerprint that matches the current one, print `Exhibit: <by> accepted these files without full proof on <date>.` (the newest such record) and exit 0.
3. **What the agent changed.** `since` is the modified time of the newest folder's `EVIDENCE.md`, or none. From every ledger file in `.evidence/.ledger/`, take the session's **work** lines (the [stop gate](stop-gate.md#2-should-it-act)'s definition), keeping those at or after `since` minus 2 seconds. A ledger file modified before that can be skipped unread. List each edited `file_path` once, then each command as `files (<first 80 characters of the command>)`.
   - None: print nothing and exit 0. A person changed the files, or no agent worked here.
   - Otherwise stop with `Exhibit: the agent changed <first> and <n> more after its latest evidence, in <folder>. Ask it to verify the work, or accept it with /exhibit:accept and why.`, then `SKIP` on its own line. Leave out ` and <n> more` when there's one; with no evidence at all, write `and there's no evidence` in place of `after its latest evidence, in <folder>`.

**Stop** means: print the lines to standard error and exit 1. When `gate.mode` is `warn`, add the line `gate.mode is warn in exhibit.yml, so this only warns.` and exit 0.

## Before a push, or any time: `prepush`

1. **The kept tests.** From every task folder, newest first, read `CRITERIA.md` as the [evidence check](evidence-check.md#reading-criteriamd) does. For each kept criterion, take each `test:` line under it (before the next criterion), with surrounding backticks removed. Keep each command once, from the newest folder that has it.
2. **None:** print `Exhibit: there are no kept tests to run.` and exit 0.
3. **Run** each one as the [check runner](check-runner.md) does: refuse a command that would change data (it counts as failed, with the refusal as its reason), run from the repo root for at most 900 seconds, and mask the output. Save the logs in `.evidence/prepush/<YYYYMMDD-HHMM>/NN-<slug>.log`, not in a task folder. A test passes if it exits 0.
4. **Skip what still holds.** If a previous `prepush` passed a command, recorded with the check runner's **state** in `.evidence/prepush/.unchanged.json`, and the runner's rules for skipping hold (same state, no database, a ledger with no change since), don't run it again.
5. **Report**: one line `FAIL  <command>  <last line of its output>` for each failure, then `Exhibit ran every kept test: <p> passed, <f> failed. Logs: .evidence/prepush/<folder>/`. If everything was skipped, print `Exhibit: nothing has changed since every kept test last passed, so nothing ran.` Exit 1 if any failed, after `SKIP`, else 0. In `warn` mode, as above.

## Installing them

Only after the user's yes ([build-gates step 7](../SKILL.md#steps)). The hooks folder is what `git rev-parse --git-path hooks` prints, from the repo root, so a `core.hooksPath` setting is honoured.

Each hook is a small `sh` script, with LF line ends, made executable. Its first line is the `sh` interpreter line Git expects, the second is the marker `# Exhibit's hook: delete this file to remove it.`, and then it runs the gate program's command, with the same interpreter search as the [wiring](overview.md#wiring-the-hooks), from the repo root. If no interpreter starts, it prints `Exhibit's <hook> hook couldn't start the gate program, so it checked nothing.` to standard error and exits 0, so a missing interpreter never blocks a commit.

**Never overwrite** a hook without the marker: leave it, and tell the user the one line they can add to it. To remove Exhibit's hooks, delete only files that hold the marker. Git doesn't share hooks through a commit: each person installs them on their own computer.

## Conformance

### Behaviour cases

| Given | Then |
|---|---|
| The agent edited a file, then wrote evidence that matches; `precommit` | Exit 0: `these files match the evidence` |
| The agent edited a file after the newest evidence; `precommit` | Exit 1: `the agent changed <file> after its latest evidence`, then `SKIP` |
| The agent edited a file, and there's no evidence; `precommit` | Exit 1, with `and there's no evidence` |
| A person changed a file, and no ledger line shows it; `precommit` | Exit 0, and nothing printed |
| The matching evidence says `NOT DONE` | Exit 1: `says NOT DONE` |
| The matching evidence has a problem, such as a missing proof file | Exit 1: `has a problem: MISSING_PROOF` |
| The user accepted the files as they are now | Exit 0: `accepted these files without full proof` |
| `gate.mode: warn`, and the agent's edit isn't covered | Exit 0, with `only warns` |
| A kept test passes; `prepush` | Exit 0: `1 passed, 0 failed`; nothing changed in `docs/` |
| `prepush` again, with a ledger and nothing changed | Exit 0: `nothing ran` |
| A kept test fails; `prepush` | Exit 1, with a `FAIL` line |
| No kept tests; `prepush` | Exit 0: `there are no kept tests to run` |
| Installing, with no hook there | Both hooks written, with the marker, LF line ends, executable |
| Installing, with someone else's `pre-commit` there | It's left as it was |
| `core.hooksPath` set to `githooks` | The hooks go in `githooks/` |
| Removing | Only files with the marker are deleted |
| A real `git commit` of an agent edit with no evidence | The commit is stopped, with the message on standard error |
