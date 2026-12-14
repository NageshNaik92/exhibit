# Exhibit deployment

Exhibit has no server. "Deploying" it means publishing a new version on GitHub, which agents then install as a plugin.

## What you need

| To | You need |
|---|---|
| Use it | An agent that supports plugins or skills, and Python 3.8 or later |
| Take screenshots | Chrome, Edge or Chromium |
| Change it | Git as well |
| Release it | Permission to merge to `master` in `github.com/nageshnaik92/exhibit` |

No accounts, API keys or secrets are needed to run it.

On Windows, `python` may open the Microsoft Store instead of running. Use `py -3` in place of `python` in the commands below.

## Set up

To use it in Claude Code:

1. Add the marketplace and install the plugin:
   ```
   /plugin marketplace add nageshnaik92/exhibit
   /plugin install exhibit@nageshnaik92
   ```
2. Start a new session.

The [README](../../README.md) has the steps for other agents.

To work on Exhibit itself:

1. Get a copy:
   ```
   git clone https://github.com/nageshnaik92/exhibit
   cd exhibit
   ```
2. Run the tests. There is nothing to install first:
   ```
   python -m unittest discover -s tests
   ```
3. Try your copy in Claude Code, for one session only:
   ```
   claude --plugin-dir .
   ```

## Configuration

| Setting | What it does | Default | Where |
|---|---|---|---|
| `EXHIBIT_BROWSER` | The browser to take screenshots with | The first Chrome, Chromium or Edge found | Environment variable |
| Private task folders | Whether task folders are shared through Git | Not shared | The marked lines in `.evidence/.gitignore` |

## Release

Users only get an update when the version number changes.

1. Create a branch and make the change.
2. Set the new version for every agent's plugin with one command, for example:
   ```
   python scripts/set_version.py 0.1.3
   ```
3. In `CHANGELOG.md`, rename `[Unreleased]` to the new version and add a new, empty `[Unreleased]` above it.
4. Update the version shown in this document, run a test round, and check the documents:
   ```
   python scripts/exhibit.py docs capture
   python scripts/exhibit.py docs round
   python scripts/exhibit.py docs check
   ```
5. Commit, push, and open a pull request.
6. Wait for every CI job to pass, then merge to `master`. Merging is the release: there is nothing else to publish.

## Check that it worked

1. Update and check the version in Claude Code:
   ```
   claude plugin marketplace update nageshnaik92
   claude plugin update exhibit@nageshnaik92
   claude plugin list
   ```
   The list should show the new version.
2. Start a new session in any project and ask for a small change. The agent should create `docs/` and end with a `VERDICT:` line.

This shows which version a copy of the code is:

```console captured b00ad78707ae
$ python scripts/exhibit.py --version
exhibit 0.1.3
```

## Roll back

Users don't get an older version number as an update, so a rollback is a new release.

1. Undo the merge on a new branch:
   ```
   git revert -m 1 <merge commit>
   ```
2. Set a version higher than the broken one, then follow the release steps above.

Documents that a newer version created in users' projects stay as they are. They are ordinary files, and each project's Git history has the earlier ones.
