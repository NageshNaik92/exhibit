---
description: Set up Exhibit for this project and its team, with exhibit.yml, .gitignore lines and the project documents.
---
Set up Exhibit in this project. It's safe to run again: nothing that exists is changed.

1. **Ask one question:** should the agent's task folders be shared with the team through Git? The default is no. Raw logs are never shared.
2. **Run the setup**, adding `--share-evidence` if they said yes:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py" init
   ```

   If `python3` isn't available, use `python` or `py -3`. Show the user what it printed.
3. **Suggest the data rules.** If the project has tables or dbt models, look for each model's key (a dbt `unique` test or a primary key) and its single source (`ref()` or `source()`). Show the `keys:` and `reconcile:` entries you'd add to `exhibit.yml`, and ask which to keep. Only then edit the file, replacing the commented examples under those settings. Never guess a key: leave out a table whose key isn't clear, and say so. Leave out `never_done_if` unless the user names a rule.
   Leave `limits` and `skills` as they are unless the user asks: the defaults suit most teams.
4. **Check the file** with `exhibit.py config`, and fix anything it reports.
5. **Offer to write the documents.** If `docs/architecture/Architecture.md` or `docs/deployment/Deployment.md` still has sections from the template, ask whether to write them now from the code. Ordinary tasks write only the sections they change. If the user says yes, follow the skill's guide to project documents, then run `exhibit.py docs sync`.
6. **Show, but don't write,** the lines that offer Exhibit to teammates in Claude Code. They go in `.claude/settings.json`, and take effect for each teammate after they trust the folder:

   ```json
   {
     "extraKnownMarketplaces": {
       "nageshnaik92": { "source": { "source": "github", "repo": "nageshnaik92/exhibit" } }
     },
     "enabledPlugins": { "exhibit@nageshnaik92": true }
   }
   ```

   If the file exists, say which keys to merge into it. Teammates with other agents can follow the install steps in Exhibit's README.
7. **Finish** with a short list of what was created or changed. Don't commit anything.

The settings in `exhibit.yml` are the team's rules. Change them only when the user asks.
