# AGENTS.md: the instructions file for every agent

`AGENTS.md`, at the root of the repo, tells any coding agent how to work in the project: how to set it up, test it and build it, and what "done" means. Codex, Cursor, GitHub Copilot and others read it. Claude Code reads it too, in two cases:
- When the project has no `CLAUDE.md` or `CLAUDE.local.md` (Claude Code 2.1.277 or later).
- When a `CLAUDE.md` imports it with a line `@AGENTS.md`. Claude Code then reads only that `CLAUDE.md`, plus the files it imports.

Use this guide only when the user asks, for example with `/exhibit:agents` or "set up AGENTS.md". Never write or change the file unasked: it changes how every agent works in the project.

## Facts first

Run `exhibit.py agents facts`. It lists, from the project's own files:
- the commands: package scripts, make targets, pytest, tox, dbt and the like
- the languages and top folders
- the data rules in `exhibit.yml`
- the project documents
- which instruction files exist

Write only what the facts show, or what you see in a file you opened. Before putting a command in the draft, run it to check that it works. A long command, such as a full build, may only need starting, or `--help`. Leave out any command that fails, and tell the user.

## What to put in it

Keep it under 150 lines: agents follow a short file better. Use these sections, and leave out any you have no facts for:

```markdown
# AGENTS.md

<One or two sentences: what the project is, from its README.>

## Setup
<The install commands from the facts, in a code block.>

## Commands
<Test, build, lint and run commands from the facts, each with one line on what it does.>

## Layout
<The main folders, one line each, from what you read in them.>

## Conventions
<Only what you can see: the formatter or linter settings, the language version, and how existing files are named.>

## Data rules
<From exhibit.yml: each table's key, and the source it must match.>

## Definition of done
<See below.>
```

## The definition of done

Every AGENTS.md that Exhibit drafts ends with this section, adapted to the project. It's how agents without the plugin learn Exhibit's way of proving work:

```markdown
## Definition of done

Work that changes files isn't done until it's proved:
1. Before the first edit, write numbered, checkable acceptance criteria.
2. For a change to tables or models, record the row count, key counts and columns first.
3. After the last edit, run a check for each criterion and keep its output.
4. Report each criterion as PASS, FAIL or UNVERIFIED with the reason, and a verdict that follows from them: any FAIL means not done.
5. Add or update the test cases in docs/testing/ and run them.
```

- Keep step 2 only if the project has tables or models.
- Keep step 5 only if the project has `docs/testing/`.
- If the project uses Exhibit, add: "Write the criteria and evidence in `.evidence/<task>/`, as Exhibit's skill describes."

## CLAUDE.md

| The project has | Suggest |
|---|---|
| Only `AGENTS.md` | Nothing more. Claude Code reads it |
| `CLAUDE.md` without `@AGENTS.md` | Adding a line `@AGENTS.md` at the top of `CLAUDE.md`, so Claude Code reads both |
| `CLAUDE.md` that repeats what's in `AGENTS.md` | Moving the shared parts into `AGENTS.md`, and keeping in `CLAUDE.md` only what's for Claude Code |

Don't suggest a symbolic link in place of the import. On Windows, it can be checked out as a plain text file.

## Checking an existing file

`exhibit.py agents check` reports problems, each with its line:
- a package script, make target or path that's gone
- a missing definition of done
- a file over 150 lines
- anything that looks like a secret

It also reports notes, such as a program that isn't installed on this computer. A note may be fine, because the program may be installed elsewhere, so ask the user.

Turn the findings into numbered suggestions. Each one gives the line, what to change and why. Make only the ones the user picks.

## Never

- Secrets, passwords, tokens or connection strings, even as examples.
- Personal details: names, emails, or who did what.
- Rules you invented, or commands you didn't see in the project.
