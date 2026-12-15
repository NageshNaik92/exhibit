---
description: Turn the latest Exhibit evidence into Markdown for a pull request description.
---
Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py" report --pr
```

If `python3` isn't available, use `python` or `py -3`.

Show the output in one fenced `markdown` block, exactly as printed, so the user can copy it. Then:

- If it says the fingerprint doesn't match, warn that the evidence is out of date and should be checked again before the PR is reviewed.
- If it finds no evidence, say so, and offer to verify the last task. Don't make up a table.
- If `gh` is installed and this branch has an open pull request (`gh pr view --json number,url`), offer to add the evidence to its description. Only if the user says yes: save the Markdown to a file outside the project, read the current description with `gh pr view --json body`, and run `gh pr edit --body-file <file>` with the current description followed by the evidence. Never replace the description, and never do this without asking.

Don't change any project file.
