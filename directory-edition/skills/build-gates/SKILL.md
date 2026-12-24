---
name: build-gates
description: Build Exhibit's gates in this project, with the user's approval at each step - the stop gate that blocks unproved "done", the ledger of what ran, the loop and call limits, the accept command, the fingerprint, the evidence check, the check runner and Git's commit hooks - from exact specs, and prove each against its conformance cases. Use only when the user asks to build, upgrade or remove the gates.
disable-model-invocation: true
---

# Build Exhibit's gates in this project

Without the gates, the exhibit skill is followed by agreement. With them, code that the user can read checks the agent's work, as the full Exhibit plugin does. This skill builds that code in the user's project, from the specs in `specs/`. **Nothing is built, and no setting changes, without the user's yes.**

## The rules

- **Build only from the specs.** They're exact: patterns, messages, file names and order. Where a spec is silent, choose the safer behaviour and write down the choice in `GATES.md`.
- **Standard library only.** Install nothing, download nothing, and don't call the network. If the language the [overview](specs/overview.md#language) asks for isn't there, stop and say so.
- **Write only** `.exhibit/gates/` and, after a yes, the hook entries in the settings file the user chose and Exhibit's two Git hooks. Change no other setting, permission or file.
- **Never weaken a case.** If a conformance case fails, fix the code. Never change a spec's expected answer, skip a case or mark it expected to fail.
- **The gates are the user's.** Never turn them off, loosen them or edit their code to get past them, during this task or any later one. Only the user asks for that.

## Steps

1. **Explain and ask.** In a few lines, say what each gate does (the table below) and what will be written. Ask:
   - which gates to build (the default is all of them);
   - where the hooks go: `.claude/settings.json` (shared with the team through Git) or `.claude/settings.local.json` (this person only).

   | Gate | Spec | Needs |
   |---|---|---|
   | Fingerprint | [fingerprint.md](specs/fingerprint.md) | Git, for the best result |
   | Evidence check | [evidence-check.md](specs/evidence-check.md) | |
   | Check runner | [check-runner.md](specs/check-runner.md) | |
   | Ledger | [ledger.md](specs/ledger.md) | Fingerprint |
   | Limits | [limits.md](specs/limits.md) | Ledger |
   | Stop gate | [stop-gate.md](specs/stop-gate.md) | Ledger, fingerprint, evidence check |
   | Accept | [accept.md](specs/accept.md) | Stop gate |
   | Commit hooks | [commit-hooks.md](specs/commit-hooks.md) | Ledger, fingerprint, evidence check, check runner, Git |

   Add any gate a chosen one needs, and say so.
2. **Start it as an Exhibit task** with the exhibit skill. The criteria: each chosen gate's conformance cases pass; one event through the real hook command gives one ledger line; the settings file changed only by the hook entries; nothing written outside `.exhibit/gates/`, that file and, if chosen, the two Git hooks.
3. **Read** [overview.md](specs/overview.md) and every chosen spec in full before writing any code.
4. **Build** the gate program in `.exhibit/gates/`, with the commands the overview lists.
5. **Test it.** Write one test for every row of every chosen spec's conformance tables, in `.exhibit/gates/tests/`, using temporary folders and repositories, never the project's own files. Run them, and fix the code until every one passes.
6. **Show the settings change, then ask.** Show the exact hook entries the overview's wiring table gives, merged into the chosen file, as a before-and-after of the keys that change. Ask whether to write them. Only after a yes, write them, changing nothing else in the file. Without a yes, stop here: the commands still work, but nothing runs on its own.
7. **Offer the commit hooks**, if that gate was chosen. Say what each does: pre-commit is a quick evidence check, and pre-push runs every kept test, the full check that day-to-day verifying leaves out. Show the folder `git rev-parse --git-path hooks` prints and each hook's text. Write them only after a yes, never over a hook that isn't Exhibit's. They're per computer: Git doesn't share hooks.
8. **Try the real thing.** Send one `PostToolUse` event for a `git status` command, with a made-up session id, through the exact command from the settings, and check that exactly one ledger line was added. Then delete that test ledger file and its `.calls.json`.
9. **Write `GATES.md`** as the overview says: `Gate spec: 1`, the language, the gates built, the settings file, whether the Git hooks are installed, each command exactly as a person types it, and any choice you made where a spec was silent.
10. **Finish** with the evidence and verdict, as the exhibit skill says. Tell the user:
   - the hooks may take effect only in a new session;
   - to remove the gates, delete their hook entries from the settings file, the `.exhibit/gates/` folder and any Git hook holding Exhibit's marker;
   - to share them, commit `.exhibit/gates/` and, if it's the shared file, `.claude/settings.json`.

## Upgrading

If `GATES.md` names an older `Gate spec:` than the specs here, say what's new, and ask before rebuilding. Then follow the steps again, keeping the user's earlier answers unless they change them.

## Other agents

Hooks are a Claude Code feature, so only Claude Code runs the ledger, limits, stop gate and accept gate on its own. In any agent, the exhibit skill can still use the `fingerprint`, `run` and `check` commands, `check` and `prepush` can run in CI, and Git runs the commit hooks whoever commits.
