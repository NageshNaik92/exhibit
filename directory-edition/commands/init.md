---
description: Set up Exhibit for this project and its team, with exhibit.yml and the evidence folder's .gitignore.
---
Set up Exhibit in this project. It's safe to run again: change nothing that exists without asking.

1. **Ask one question:** should the agent's task folders be shared with the team through Git? The default is no. Raw logs are never shared.
2. **Create `.evidence/.gitignore`** from the exhibit skill's `templates/evidence-gitignore.md`, if it doesn't exist. If they want to share task folders, leave out the two lines the template marks.
3. **Write `exhibit.yml`** at the repo root, if there's none, with only `commit_evidence:` set to their answer. The exhibit skill's `references/config.md` lists every other setting.
4. **Suggest the data rules.** If the project has tables or dbt models, look for each model's key (a dbt `unique` test or a primary key) and its single source (`ref()` or `source()`). Show the `data.keys` and `data.reconcile` entries you'd add, and ask which to keep. Never guess a key: leave out a table whose key isn't clear, and say so. Leave out `never_done_if` unless the user names a rule.
5. **Mention the gates once.** Without them, the method is followed by agreement. If they want the stop gate, the ledger and the limits checked by code, the build-gates skill builds them in this project, with their approval at each step.
6. **Finish** with a short list of what was created or changed. Don't commit anything.

The settings in `exhibit.yml` are the team's rules. Change them only when the user asks.
