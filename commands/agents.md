---
description: Write or update AGENTS.md, the file that tells every agent how to work in this project. Shows a draft or suggestions first, and writes nothing without your yes.
---
Help the user with this project's AGENTS.md, the instructions file that Codex, Cursor, GitHub Copilot, Claude Code and other agents read. An instructions file changes how every agent works in the project, so **write nothing until the user says yes**.

Run Exhibit's commands with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py"`. If `python3` isn't available, use `python` or `py -3`. Read the guide first: `${CLAUDE_PLUGIN_ROOT}/skills/exhibit/references/agents-md.md`.

**If there's no AGENTS.md:**
1. Run `exhibit.py agents facts`. Write only from its facts and from files you open. Don't guess a command, a convention or a rule.
2. Try each command you plan to include, briefly, to see that it runs. Leave out any that fail, and say why.
3. Draft the file as the guide says, under 150 lines.
4. **Show the whole draft, and ask whether to write it.** Write `AGENTS.md` only after a yes.
5. If there's a `CLAUDE.md` without a line `@AGENTS.md`, suggest adding that line, and add it only after a yes.

**If AGENTS.md exists:**
1. Run `exhibit.py agents check`, and read the file.
2. **Show numbered suggestions.** Each one names the line, what to change, and why. Start with the problems the check found, such as a script, make target or path that's gone, or a missing definition of done. Then add anything the facts show is missing.
3. **Ask which to make.** Edit only the ones the user picks, and nothing else in the file.
4. Run `exhibit.py agents check` again and show the result.

Never put secrets, personal details or anything from outside the project in the file. Don't commit anything.
