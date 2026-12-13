# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]

### Added
- `exhibit.py fingerprint`: identifies the exact state of the code, so evidence can be checked against it later. Evidence written with the plugin now records a real fingerprint instead of `UNAVAILABLE` (F03).
- `exhibit.py validate`: checks a task's evidence for missing rows, missing proof files, and verdicts that don't match the rows (F03).
- `exhibit.py report`: shows the latest evidence and whether the code has changed since. `--pr` prints a version to paste into a pull request (F03).

## [0.1.2]

### Added
- `[keep]` tag for criteria that should stay true after the task.
- `.evidence/CHECKS.md`, one combined file of every `[keep]` criterion and how to check it, so that anyone can rerun them.
- `.evidence/.gitignore`, created by the skill: only the combined checks are shared through Git. Task folders stay private unless you choose to share them.
- Each task records who did it, using their Git name (or else the name they gave the agent, or their computer login), in the folder name and on a `By:` line.

### Changed
- `Check by hand: 9` is now `Need to check separately: #9 <what to check>`, because a bare number looked like a count.


## [0.1.1]

### Added
- `exhibit` skill: the method, criteria and evidence templates, and references for the evidence format, verdicts and red flags (F02).
- Packaging for Cursor, Codex and GitHub Copilot CLI, and install steps for other agents.

### Changed
- One command, `scripts/set_version.py`, sets the same version for every agent's plugin.

## [0.1.0]

### Added
- Plugin scaffold: plugin and marketplace manifests, stub CLI, smoke tests, CI, and PR and issue templates (F01).
