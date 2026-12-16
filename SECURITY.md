# Security

## What Exhibit does and doesn't do

- **No network.** Exhibit connects to nothing. It has no server, account or telemetry. Your project's own commands, which Exhibit runs for test rounds, can use the network if your project does.
- **No secrets.** It stores no credentials. Data checks run with the tools and sign-ins your project already has.
- **Read-only checks.** The data checks only read. The guides' queries are tested to make sure none of them changes data.
- **Files in your project only.** The ledger in `.evidence/.ledger/` holds the text of each command the agent ran, so it stays out of Git. If a password was ever typed into a command, it's in there: delete the folder at any time.
- **Screenshots** use a browser already on your computer, in an empty temporary profile that can't see your tabs, cookies or sign-ins.
- **The stop gate isn't a security boundary.** It catches skipped steps and overconfidence. An agent that set out to deceive could get past it.

## Reporting a vulnerability

Please don't open a public issue for a security problem.

Report it privately through GitHub: on the [repository](https://github.com/nageshnaik92/exhibit), open the **Security** tab and choose **Report a vulnerability**. Include what you found, how to reproduce it, and what it could affect.

You'll get a reply as soon as possible. Once it's fixed, the release notes will credit you, unless you'd rather not be named.

## Supported versions

Fixes go into the latest release. Update with the commands in the [README](README.md#update).
