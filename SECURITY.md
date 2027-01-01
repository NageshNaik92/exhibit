# Security

## What Exhibit does and doesn't do

- **No network.** Exhibit connects to nothing. It has no server, account or telemetry. Your project's own commands, which Exhibit runs for test rounds, can use the network if your project does.
- **No secrets.** It stores no credentials. Data checks run with the tools and sign-ins your project already has.
- **Read-only checks.** The data checks only read. The guides' queries are tested to make sure none of them changes data.
- **Files in your project only.** The ledger in `.evidence/.ledger/` holds the text of each command the agent ran, so it stays out of Git. Secrets it recognises are masked first, but it can't recognise every one: delete the folder at any time.
- **Secrets are masked.** Private keys, well-known tokens (AWS, GitHub, GitLab, Anthropic, Slack, Stripe, Google), passwords in URLs, `PGPASSWORD=` and similar settings, bearer tokens, and any `mask:` patterns you set become `[masked]` in saved output, in test round results, in output captured into the project documents, and in the ledger. `exhibit.py validate` reports a task folder file that still holds one.
- **Checking again runs only what you've read.** `exhibit.py recheck` lists the commands saved in a task folder and runs nothing. Only `exhibit.py recheck --run` runs them, and never one that would change or delete data, or one with a masked secret in it. Task folders from someone else's repository are their commands: read the list before you use `--run`.
- **The read-only filter is a safety net, not a sandbox.** Exhibit refuses commands it recognises as changing or deleting data or files, including output sent into a file with `>`, `tee`, `sed -i`, `mv`, `Set-Content` and the like. A script can still do what it likes, so use a read-only database account for checks where you can.
- **Some commands run what's written in files.** `exhibit.py verify` runs the checks in `CRITERIA.md`, and `docs sync` runs the test cases in `docs/testing/`. In someone else's repository, read those files first.
- **In CI,** the action only reads files. With `recheck: "true"`, it runs the pull request's own commands, so treat it like running its tests: don't give that job secrets on pull requests from people you don't trust.
- **The benchmark** starts agents that can run commands in temporary folders. It isn't part of the plugin, and runs only when you start it.
- **Result files are read with care.** JUnit XML files that declare entities aren't read, and result files over 50 MB are skipped.
- **Screenshots** use a browser already on your computer, in an empty temporary profile that can't see your tabs, cookies or sign-ins.
- **Only Exhibit writes its records.** The hook before edits refuses an edit to the ledger or to `docs/testing/accepted/`. An acceptance counts only if it came after the agent last touched those records, or wrote text naming them, so a line the agent adds can't pass for yours.
- **The stop gate isn't a security boundary.** It catches skipped steps and overconfidence. An agent that set out to deceive, for example with code it hides from the ledger, could still get past it.
- **The workflows** pin each action to a commit, check out without keeping the token, and get Dependabot updates.

## Reporting a vulnerability

Please don't open a public issue for a security problem.

Report it privately through GitHub: on the [repository](https://github.com/nageshnaik92/exhibit), open the **Security** tab and choose **Report a vulnerability**. Include what you found, how to reproduce it, and what it could affect.

You'll get a reply as soon as possible. Once it's fixed, the release notes will credit you, unless you'd rather not be named.

## Supported versions

Fixes go into the latest release. Update with the commands in the [README](README.md#update).
