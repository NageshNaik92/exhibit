# Exhibit

> **Exhibit A: proof your agent actually did it.**

The completion gate for agent work, data first. Your agent can't say "done" until the numbers reconcile and the evidence is on file.

**Status: work in progress.** The plugin installs, but it has no skills or hooks yet, so it doesn't check or block anything.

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
