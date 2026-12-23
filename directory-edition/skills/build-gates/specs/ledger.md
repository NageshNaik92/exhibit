# The ledger: what the agent actually ran and changed

**Runs on** `PostToolUse` (in the background) and `PostToolUseFailure`, for `Bash`, `PowerShell`, `Edit`, `Write`, `MultiEdit` and `NotebookEdit`. Claude Code calls it after each tool call, so the agent doesn't decide what goes in. Outputs are stored only as hashes. The [stop gate](stop-gate.md), [limits](limits.md) and [accept](accept.md) read it.

## Where

`<evidence folder>/.ledger/<session>.jsonl`, one JSON object per line. `<session>` is `session_id` with every character outside `A-Z a-z 0-9 _ -` replaced by `_`, cut to 100 characters, or `unknown`. When the folder is first made, write a `.gitignore` in it holding `*`.

**Adding a line** must work while other hooks add theirs: open for appending and write the whole line in one write. On Windows, appending isn't one step, so hold a lock on byte 2^30 of the file while writing. Create the file readable by its owner only.

**Reading** skips any line that isn't a JSON object.

## The line for a command (`Bash`, `PowerShell`)

Skip the event if `tool_input.command` isn't text.

| Key | Value |
|---|---|
| `v`, `ts`, `session`, `tool` | 1, the time, `session_id`, `tool_name` |
| `agent` | `agent_id`, only when there is one |
| `prompt` | `prompt_id`, cut to 100 characters, only when there is one |
| `command` | The command, [masked](check-runner.md#masking), then cut to 2,000 characters |
| `exit_code` | See below |
| `failed` | `true` on `PostToolUseFailure`, unless `is_interrupt` is true (the user pressed Esc) |
| `background` | `true` if `tool_input.run_in_background` or `tool_response.backgroundTaskId` is set |
| `stdout_sha256`, `stderr_sha256` | SHA-256 of each output as UTF-8 (a value that isn't text is first written as JSON). Not on failures |
| `output_bytes` | The outputs' size in bytes; on a failure, the error text's |
| `changes_files` | Whether the command is sure to change project files: see below |

`exit_code`: on a failure, the number in `error` after `Exit code ` (optionally after `Error: `), else `null`. On success: `null` for a background command, or when `tool_response.interrupted` or `tool_response.returnCodeInterpretation` is set; otherwise 0, because a failing command arrives as `PostToolUseFailure`.

## The line for an edit (`Edit`, `Write`, `MultiEdit`, `NotebookEdit`)

Only on `PostToolUse`. The path is `tool_input.file_path`, else `tool_input.notebook_path`; skip the event if neither is text. Join it to the root, resolve links, and work out its path from the root with forward slashes, or none if it's outside the project.

| Case | Keys besides `v`, `ts`, `session`, `tool`, `agent`, `prompt` |
|---|---|
| Inside the evidence folder | `file_path` (from the root), `changes_files: false`, `evidence: true` |
| Git ignores it (`git check-ignore -q -- <path>` exits 0) | `file_path`, `post_sha256`, `changes_files: false`, `ignored: true` |
| Anywhere else | `file_path` (from the root, or the full path with forward slashes when outside), `post_sha256`, `changes_files`: true only inside the project |

`post_sha256` is the SHA-256 of the file's bytes now, or `null` if it can't be read. Other tools aren't recorded.

## Lines that aren't tool calls

`{"v": 1, "ts": ..., "event": NAME, ...details}`. The events are `start`, `criteria`, `stale_note`, `criteria_note` (below), `failing`, `limit`, `circle` ([limits](limits.md)) and `accepted` ([accept](accept.md)).

## After writing the line

In this order. Stop at the first that answers: the event gets one answer at most.

1. **Count it.** If the line has `prompt` and isn't `evidence`, add one to the request's count ([limits](limits.md#the-counts-file)).
2. **Edited** means: the line has `file_path`, `changes_files` is true, and the path doesn't start with one of the [paths the fingerprint ignores](fingerprint.md#what-doesnt-count).
3. **Start.** If this was the ledger's first line and `changes_files` is false, add `start` with `fingerprint`: the files' fingerprint now. The stop gate uses it to tell whether later commands changed anything.
4. **Stale evidence.** Otherwise, if edited: take the current task's `EVIDENCE.md`. If it exists, was written at or after the ledger's first line, more than 2 seconds ago, and no `stale_note` has `evidence` equal to `<task folder name>@<its modified time in whole seconds>`, add that `stale_note` and send the agent: `Exhibit: you changed <file> after writing <task>/EVIDENCE.md, so that evidence is out of date. Run the checks again and update it before you say the work is done.`
5. **Criteria first.** If edited and nothing was said yet, and this is the session's first edited line: a task is **open** if it's one of the 5 newest task folders, has a `CRITERIA.md`, and either is the newest folder made since the ledger's first line (folder names give only the minute, so a folder made up to 60 seconds before counts) or has no `EVIDENCE.md`. If no task is open, add `criteria_note` with `file` and send the agent: `Exhibit: you changed <file> before writing this task's criteria. Before your next edit, load the exhibit skill: start the task and write CRITERIA.md, then check this change against it.`
6. **Freeze the criteria.** If `changes_files` is true and the path (if any) isn't an ignored one: if the current task has a `CRITERIA.md` and no `criteria` line names that task yet, add `criteria` with `task` (the folder name), `items` (each criterion's number as text, mapped to its text) and `changed` (how many `Changed:` lines it has). The stop gate uses it to spot criteria changed silently later. The [evidence check](evidence-check.md#reading-criteriamd) says how to read the file.

Then, on `PostToolUseFailure`, run [limits after a failure](limits.md#the-same-failure). On `PostToolUse`, if nothing was said, run [limits after a call](limits.md#after-a-call).

## Does a command change files?

Missing a change is better than calling a read-only command a change. Work on the command with its quoted text removed:

1. **Heredocs:** replace each heredoc's body with nothing, keeping the line that starts it.
2. **Quotes:** replace each quoted string with `""`, except one straight after `>`, which is where output goes.
3. It **changes files** if the `CHANGES` pattern matches, or any output redirection (`REDIRECT`) goes to a file in the project.

A redirection target, with quotes removed, is **not** in the project if it's empty, starts with `$`, `&` or `~`, is `nul` in any case, contains `.evidence/` or the evidence folder's path from the root, or starts with `/dev/`. On Windows, `/c/...` means `C:/...`. A relative target is in the project. An absolute one is in the project if it's under the root.

Patterns, in Python `re` syntax with the flags shown:

```text
CHANGES (VERBOSE, IGNORECASE):
(?:^|[;&|({\n]|\b(?:sudo|then|do|else)\s)\s*(?:
    dbt\s(?:.*\s)?(?:run|build|seed|snapshot)\b
  | git\s(?:-\S+\s+(?:\S+\s+)?)*(?:commit|merge|rebase|checkout|switch|restore|reset|apply|am|pull|stash(?!\s+(?:list|show))|cherry-pick|revert|rm|mv)\b
  | sed\s(?:.*\s)?-[a-zA-Z]*i
  | (?:mv|rm|cp|tee|touch|patch)\s
  | (?:npm|pnpm|yarn|bun)\s+(?:install|ci|add|remove|run\s+build)\b
  | (?:\S*python\S*\s+-m\s+|py\s+(?:-\S+\s+)*-m\s+)?pip3?\s+(?:install|uninstall)\b
  | (?:Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Move-Item|Copy-Item|Rename-Item)\b
)

REDIRECT:  (?<![-=<])>{1,2}\s*("[^"]*"|'[^']*'|[^\s;&|()<>]+)
HEREDOC (DOTALL, MULTILINE):  (<<-?\s*(['"]?)(\w+)\2[^\n]*\n).*?^\s*\3\s*$     replace with group 1
QUOTED (DOTALL):  (>\s*)?("(?:\\.|[^"\\])*"|'[^']*')     keep if group 1 matched, else replace with ""
```

## Conformance

### Change cases

| Command | Changes files? |
|---|---|
| `dbt run` | yes |
| `cd x && dbt --quiet build` | yes |
| `git commit -m 'x'` | yes |
| `git -C repo merge a` | yes |
| `sed -i 's/a/b/' x` | yes |
| `rm -rf build` | yes |
| `sudo rm x` | yes |
| `mv a b` | yes |
| `a; cp b c` | yes |
| `echo hi > out.txt` | yes |
| `if true; then rm x; fi` | yes |
| `Set-Content a.txt hi` | yes |
| `Get-Date \| Out-File x.txt` | yes |
| `dbt test` | no |
| `dbt show --inline 'select 1'` | no |
| `git status` | no |
| `git log --oneline` | no |
| `git diff` | no |
| `git stash list` | no |
| `sed -n 1,5p x` | no |
| `grep rm x` | no |
| `docker run --rm img` | no |
| `echo 'rm -rf x'` | no |
| `ls 2>/dev/null` | no |
| `pytest > /dev/null 2>&1` | no |
| `npm test` | no |
| `python x.py > .evidence/a/logs/x.log` | no |

### Behaviour cases

| Given | Then |
|---|---|
| The session's first call is `git status` | Two lines: the command, then `start` with the fingerprint |
| A `Write` inside the evidence folder | `changes_files: false`, `evidence: true`; not counted |
| A `Write` to a file Git ignores | `changes_files: false`, `ignored: true` |
| A `Write` to a file outside the project | `changes_files: false`, the full path recorded |
| A failing command, `error` is `Exit code 3` | `exit_code: 3`, `failed: true` |
| The same, with `is_interrupt: true` | `exit_code: 3`, no `failed` |
| A background command | `background: true`, `exit_code: null` |
| An edit after this session's `EVIDENCE.md` was written | The stale note, once for that evidence |
| The session's first edit, with no open task | The criteria-first note, once |
| Three interpreters in the hook command, one event | Exactly one ledger line |
