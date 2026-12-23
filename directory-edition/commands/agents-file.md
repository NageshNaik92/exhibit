---
description: Write or update the project's instructions file for every agent (AGENTS.md). Shows a draft or suggestions first, and writes nothing without your yes.
---
Help the user with this project's instructions file, `AGENTS.md`, which Codex, Cursor, GitHub Copilot, Claude Code and other agents read. It changes how every agent works in the project, so **write nothing until the user says yes**. Follow the exhibit skill's guide, `references/agents-md.md`.

**If there's no such file:**
1. Gather the facts the guide lists from the project's own files. Don't guess a command, a convention or a rule.
2. Try each command you plan to include, briefly, to see that it runs. Leave out any that fail, and say why.
3. Draft the file as the guide says, under 150 lines.
4. **Show the whole draft, and ask whether to write it.** Write it only after a yes.

**If it exists:**
1. Read it, and look for the problems the guide lists.
2. **Show numbered suggestions.** Each one names the line, what to change, and why.
3. **Ask which to make.** Edit only the ones the user picks, and nothing else in the file.

Never put secrets, personal details or anything from outside the project in the file. Don't commit anything.
