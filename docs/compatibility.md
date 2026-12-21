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

Every agent gets the same skill: criteria first, then evidence with a verdict, data checks for changes to tables and models, project documents that are kept up to date, and the team's rules in `exhibit.yml`. The stop gate, which blocks an unproven "done", and `/exhibit:accept` work in Claude Code only, so the gate's settings do nothing elsewhere. Cursor and GitHub Copilot CLI may list the command, but nothing is recorded there.

`/exhibit:init`, `/exhibit:report`, `/exhibit:pr` and `/exhibit:agents` are Claude Code commands. In other agents, ask for the same thing in words, such as "set up Exhibit", "show the Exhibit report" or "check our AGENTS.md": the agent runs `exhibit.py init`, `exhibit.py report` or `exhibit.py agents check` itself.

`npx skills` copies only the skill folder, so `scripts/exhibit.py` isn't included. Evidence written that way says `Fingerprint: UNAVAILABLE`, and the agent can update the documents' text files but can't run test rounds, take screenshots with `exhibit.py shot`, or build the Excel and Word files.

## Models

The skill and guides were last reviewed on 20 December 2026, with Claude Code 2.1.353 on Windows 11.

| Model | Evals without a shell (`answer-a-question`, `explain-a-result`) | Eval with a shell (`fix-a-bug`) | Benchmark |
|---|---|---|---|
| Claude Opus 5.5 | Pass | Not yet: needs macOS or Linux | Yes |
| Claude Sonnet 5.5 | Pass | Not yet | Not yet |
| Claude Haiku 5.5 | Pass | Not yet | Yes. It often loads the skill only after its first edit, when the stop gate sends it back |

## Alongside other plugins

| Plugin | Tested |
|---|---|
| superpowers 7.1.0 | Yes: both loaded in Claude Code 2.1.346 on Windows 11, in 2 runs of the demo. Both loaded, superpowers' startup hook ran, and Exhibit's evidence passed `exhibit.py validate`. See [Exhibit with superpowers](with-superpowers.md) |

## The Claude Code extension for VS Code

The extension uses the same plugins as Claude Code in a terminal. The live tests ran the Claude Code program that ships with the extension (2.1.346), but the stop gate hasn't yet been tried from the extension's own chat panel.

## Hooks: the ledger, the stop gate and the override

These are for Claude Code. They need Python 3.8 or later as `python3`, `python` or `py`. Without one, nothing is recorded or blocked, and `/exhibit:accept` says that it did nothing. The override relies on Claude Code's `UserPromptExpansion` hook. It was tested with 2.1.346, and older versions may not have it.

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
- Every hook runs the same command, which tries `python3`, `python` and `py` in turn. The first one that works reads the input, so the others find nothing to do. Use only `;` and the plugin's own path in it, because it must run in `sh` and in Windows PowerShell 5.1. `exhibit.py hook` works out which hook it is from the input.
