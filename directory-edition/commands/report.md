---
description: Show the latest Exhibit evidence for this project, and whether the code has changed since it was checked.
---
Show the user the latest evidence. Don't change any file.

1. Find the newest task folder in `.evidence/` (or the `evidence_dir` that `exhibit.yml` names) that has an `EVIDENCE.md`. If there's none, say: "No evidence yet for this repo. Want me to verify the last task?" Do nothing more unless the user says yes.
2. Show its title, who did it, when, the verdict and any `Need to check separately:` or `Needs:` line, then the table as it is, without adding to it.
3. If a project file changed after the evidence's `Completed:` time, say in one sentence that the evidence may be out of date.
