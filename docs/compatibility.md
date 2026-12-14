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

Every agent gets the same skill: criteria first, then evidence with a verdict, and project documents that are kept up to date. The hard block on an unproven "done" is planned for Claude Code only.

`npx skills` copies only the skill folder, so `scripts/exhibit.py` isn't included. Evidence written that way says `Fingerprint: UNAVAILABLE`, and the agent can update the documents' text files but can't run test rounds, take screenshots with `exhibit.py shot`, or build the Excel and Word files.

## Ledger hook

The hook that records commands and edits is for Claude Code. It needs Python 3.8 or later as `python3`, `python` or `py`. Without one, nothing is recorded and your work isn't affected.

| Where | Tested |
|---|---|
| Claude Code on Windows, with Git Bash | Yes: 2.1.346 on Windows 11 |
| Claude Code on Windows, without Git Bash | The hook command runs in PowerShell in the tests, but not yet in a live session |
| Claude Code on macOS and Linux | Not yet in a live session. CI runs the hook command with `sh` |
| Cursor | Doesn't load it |
| Codex, GitHub Copilot CLI | Not yet. Both read `.claude-plugin/plugin.json`, so they may load it. Codex asks you to trust a plugin's hooks first |

## Screenshots

| Tool | Tested |
|---|---|
| `exhibit.py shot` with Chrome | Yes: on Windows 11, and by CI on Windows, macOS and Ubuntu |
| `exhibit.py shot` with Edge | Yes: on Windows 11 |
| `shot.mjs` with Playwright | Not yet: CI is set up to check it on Ubuntu |

Set `EXHIBIT_BROWSER` to the path of a browser to choose which one `exhibit.py shot` uses.

## Word documents

Exhibit doesn't need Word to build them.

| App | Tested |
|---|---|
| Word | Yes: Word 16 on Windows 11. Opens without a repair |
| LibreOffice | By CI on Ubuntu, with `tests/test_libreoffice.py` |
| Pages, Google Docs | Not yet. If one can't draw the diagrams, it shows them as a list of connections |
| None | The `.md` files are complete documents, and GitHub draws the diagrams |

## Spreadsheet apps

Exhibit doesn't need one to build the test workbook. To open and fill it in:

| App | Tested |
|---|---|
| Excel | Yes: Excel 16 on Windows 11. Opens without a repair, and entries are read back |
| LibreOffice | By CI on Ubuntu, with `tests/test_libreoffice.py` |
| Numbers, Google Sheets | Not yet. Both can open and export `.xlsx`. If one drops the hidden sheet that Exhibit needs, Exhibit says so and changes nothing |
| None | `docs/testing/Test-Report.md` shows everything, and `exhibit.py docs result` records manual results |

## For maintainers

- `python scripts/set_version.py 0.1.2` sets the version for every agent, and the tests fail if any plugin is out of step. Codex and Copilot CLI read `.claude-plugin/plugin.json`, so they have no version of their own.
- **Don't add `hooks/hooks.json`.** Cursor, Codex and Copilot CLI load that path by default, and Cursor's hook format isn't the same as Claude Code's. Claude Code's hooks are in `hooks/claude-code.json`, which only `.claude-plugin/plugin.json` points to.
- The hook command ends in `$true` so that it works in both shells: `sh` reads it as nothing and loads `hooks/ledger`, and PowerShell reads it as `True` and loads `hooks/ledgerTrue.cmd`.
