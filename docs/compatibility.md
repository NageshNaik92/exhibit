# Compatibility

| Agent | How it installs Exhibit | Files it reads | Tested |
|---|---|---|---|
| Claude Code | Plugin | `.claude-plugin/` | Yes: 2.1.346 on Windows 11 |
| Cursor | Plugin | `.cursor-plugin/` | Not yet |
| Codex | Plugin | `.claude-plugin/plugin.json`, `.agents/plugins/marketplace.json` | Not yet |
| GitHub Copilot CLI | Plugin | `.claude-plugin/` | Not yet |
| Other agents | `npx skills` | `skills/exhibit/` | Not yet |

"Not yet" means the files follow the published format, but nobody has confirmed an install in that agent.

## What each agent gets

Every agent gets the same skill: criteria first, then an evidence table with a verdict. The hard block on an unproven "done" is planned for Claude Code only.

`npx skills` copies only the skill folder, so `scripts/exhibit.py` isn't included. Evidence written that way says `Fingerprint: UNAVAILABLE`.

## For maintainers

- `python scripts/set_version.py 0.1.2` sets the version for every agent, and the tests fail if any plugin is out of step. Codex and Copilot CLI read `.claude-plugin/plugin.json`, so they have no version of their own.
- **Before adding `hooks/hooks.json`:** Cursor, Codex and Copilot CLI load that path by default, and Cursor's hook format isn't the same as Claude Code's. Make sure a Claude Code hooks file isn't picked up by the other agents.
