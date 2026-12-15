---
description: Show the latest Exhibit evidence for this project, and whether the code has changed since it was checked.
---
Show the user the latest evidence. Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py" report
```

If `python3` isn't available, use `python` or `py -3`.

- Show what it prints as it is, without adding to it.
- If it finds no evidence, say: "No evidence yet for this repo. Want me to verify the last task?" Do nothing more unless the user says yes.
- If it says the fingerprint doesn't match, say in one sentence that the files changed after the checks, so the evidence is out of date.

Don't change any file.
