# Gate spec 1: what every gate shares

This is version 1 of the gate specs. Write `Gate spec: 1` in `.exhibit/gates/GATES.md`, so a later version can tell what to upgrade.

## Where it goes

Everything is in the user's project, where they can read it, review it and commit it:

| Path | What it is |
|---|---|
| `.exhibit/gates/` | The gate program: one entry point with the commands below, plus any modules it needs |
| `.exhibit/gates/tests/` | One test for each conformance case in these specs |
| `.exhibit/gates/GATES.md` | `Gate spec: 1`, the language, which gates are built, which settings file holds the hooks, and each command exactly as a person types it |
| `.evidence/.ledger/` | What the gates record while they run. Never shared through Git: the ledger writes a `.gitignore` holding `*` in this folder |

## Language

Use the standard library only, so nothing needs installing:
- **Python 3.8 or later**, if the computer has it. This is what the reference plugin uses.
- Otherwise **Node 18 or later**, with no packages.
- If neither is there, stop and tell the user. Don't install anything.

It must work on Windows, macOS and Linux. Read and write files as UTF-8. Compare paths with forward slashes.

## Commands

| Command | Used by | What it does |
|---|---|---|
| `hook` | Claude Code | Reads one hook event from standard input and handles it ([ledger](ledger.md), [limits](limits.md), [stop gate](stop-gate.md), [accept](accept.md)) |
| `fingerprint` | The agent | Prints the [fingerprint](fingerprint.md) of the project's files |
| `run <name> -- <command>` | The agent | Runs a read-only check and saves its output ([check runner](check-runner.md)) |
| `check [task folder]` | The agent, CI | Checks a task's evidence; exits 1 if there are problems ([evidence check](evidence-check.md)) |
| `precommit` | Git's pre-commit hook | A quick check that the agent's work has evidence ([commit hooks](commit-hooks.md)) |
| `prepush` | Git's pre-push hook, or a person | Runs every kept test from every task: the full check ([commit hooks](commit-hooks.md)) |

## Wiring the hooks

Add one hook entry of type `command` per row below, to the settings file the user chose: `.claude/settings.json` to share them with the team, or `.claude/settings.local.json` for this person only. Merge into what's there and change nothing else. Each runs the gate program's `hook` command, with the program's path starting from the `CLAUDE_PROJECT_DIR` variable, so it works from any folder.

| Gate | Event | Matcher | async | timeout (seconds) |
|---|---|---|---|---|
| Ledger and limits | `PostToolUse` | `Bash\|PowerShell\|Edit\|Write\|MultiEdit\|NotebookEdit` | true | 30 |
| Ledger and limits | `PostToolUseFailure` | `Bash\|PowerShell` | false | 30 |
| Stop gate | `Stop` | none | false | 60 |
| Accept | `UserPromptExpansion` | `exhibit:accept` | false | 30 |

**Finding the interpreter.** Windows, macOS and Linux name it differently (`python3`, `python` or `py` for Python). A hook command can try each name in turn, separated by `;`, ending with `exit 0`, so it starts on any of them. The first interpreter that starts reads standard input, so the event is handled once. Test that by sending one event through the full command and counting the ledger lines: there must be exactly one.

## Reading an event

Claude Code sends one JSON object on standard input. Read at most 50 MB. Anything that isn't a JSON object counts as `{}`. These are the fields the gates use:

| Field | Events | Meaning |
|---|---|---|
| `hook_event_name` | all | Which event this is |
| `session_id` | all | The session; names the ledger file |
| `prompt_id` | all | The user's request that this belongs to |
| `cwd` | all | The agent's current folder |
| `tool_name`, `tool_input` | tool events | The tool, and what it was given: `command`, `file_path`, `notebook_path`, `run_in_background` |
| `tool_response` | `PostToolUse` | `stdout`, `stderr`, `interrupted`, `returnCodeInterpretation`, `backgroundTaskId`. It can be a plain string, which counts as `stdout` |
| `error`, `is_interrupt` | `PostToolUseFailure` | The error text, such as `Exit code 3`, and whether the user pressed Esc |
| `agent_id` | tool events | Set when a subagent made the call |
| `last_assistant_message` | `Stop` | The agent's final message |
| `transcript_path` | all | Claude Code's transcript, for counting tokens |
| `command_name`, `command_args` | `UserPromptExpansion` | The command the user typed, and what followed it |

**The project's root** is the `CLAUDE_PROJECT_DIR` variable, else `cwd`, else the current folder; then the nearest folder at or above it that holds `.git`. If none does, use the starting folder.

## Answering

Write at most **one** JSON object to standard output per event, in ASCII (escape anything else), then a newline. These are the only shapes:

| Shape | JSON | Effect |
|---|---|---|
| Block | `{"decision": "block", "reason": R}`, plus `"systemMessage": N` when there's a note for the user | The agent can't stop, and reads R |
| End the turn | `{"continue": false, "stopReason": R}` | The agent's turn ends; the user reads R |
| Note to the user | `{"systemMessage": N}` | Nothing stops |
| Note to the agent | `{"hookSpecificOutput": {"hookEventName": E, "additionalContext": C}}` | The agent reads C, from a background hook on its next turn |
| Note to both | `{"systemMessage": N, "hookSpecificOutput": {"hookEventName": E, "additionalContext": C}}` | Both read it; nothing stops |
| Nothing | no output | Carry on |

**A gate never gets in the way of the user's work by failing.** Catch every error. Always exit with code 0. On an error, write one line starting `exhibit: hook skipped (` to standard error, and no JSON. The stop gate and accept gate have their own rules for errors in their specs.

## The settings it reads

The gates read `exhibit.yml` at the repo root (or `exhibit.json` with the same shape; both at once is an error). Only these settings matter to them:

| Setting | Default | Allowed |
|---|---|---|
| `evidence_dir` | `.evidence` | A folder inside the project |
| `gate.mode` | `block` | `block` or `warn` |
| `gate.max_blocks_per_request` | 3 | 1 to 8 |
| `limits.same_failure` | 5 | 0 or more; 0 turns it off |
| `limits.tool_calls` | 400 | 0 or more; 0 turns it off |
| `limits.tokens` | 0 | 0 or more; 0 turns it off |
| `mask` | none | A list of regular expressions |

A setting that's missing takes its default. If the file can't be read, or a value isn't allowed, use every default, and tell the user once per session (see the [stop gate](stop-gate.md)). A YAML reader isn't in every standard library: reading the simple `key: value` nesting and lists that these settings use is enough.

## Times and records

Every ledger line has `"v": 1` and `"ts"`, the local time with its offset and milliseconds, such as `2026-12-13T09:30:00.123+11:00`. Two lines less than **2 seconds** apart may be out of order, because hooks run in the background: wherever a spec compares times, it allows those 2 seconds.

**Task folders** are the folders in the evidence folder whose names start with a date, `YYYYMMDD-HHMM-`, newest first by name. The newest is the current task.
