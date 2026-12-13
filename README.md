# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: work in progress.** The `exhibit` skill tells the agent to set acceptance criteria first and finish with an evidence table. Nothing enforces that yet: the hooks that block an unproven "done" are still to come.

## Install

In Claude Code:

```
/plugin marketplace add nageshnaik92/exhibit
/plugin install exhibit@nageshnaik92
```

## Development

Python 3.8+, standard library only.

```
python -m unittest discover -s tests -v
```

## Licence

[MIT](LICENSE)
