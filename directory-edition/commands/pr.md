---
description: Turn the latest Exhibit evidence into Markdown for a pull request description.
---
Turn the latest evidence into Markdown for a pull request. Don't change any project file.

1. Find the newest task folder in `.evidence/` (or the `evidence_dir` that `exhibit.yml` names) that has an `EVIDENCE.md`. If there's none, say so and offer to verify the last task. Don't make up a table.
2. Write a section headed `## Evidence`: the verdict line, any `Need to check separately:` line, the table exactly as it is, and the task folder's name. Show it in one fenced `markdown` block, so the user can copy it.
3. If the project has `.exhibit/gates/GATES.md`, compare the evidence's fingerprint with what the gate program's `fingerprint` command prints. If they differ, warn that the evidence is out of date and should be checked again before the PR is reviewed.
4. If the user asks you to add it to the pull request, add it after the current description. Never replace the description, and never do this without asking.
