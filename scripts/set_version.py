#!/usr/bin/env python3
"""Give every Exhibit plugin manifest the same version.

    python scripts/set_version.py 1.1.0    set this version everywhere, and date the changelog's Unreleased section
    python scripts/set_version.py          copy the Claude Code version to the rest; the changelog is left alone
"""
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The first manifest is the one the others are copied from.
# When you add a manifest for another agent, list it here.
MANIFESTS = (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "directory-edition/.claude-plugin/plugin.json")
CHANGELOG = "CHANGELOG.md"
UNRELEASED = re.compile(r"^## \[Unreleased\](\r?\n)", re.M)


def release_notes(text, version, today):
    """Return the changelog with its Unreleased section named for this version and dated, and a new empty Unreleased
    section above it. Unchanged if the version already has a section or there's no Unreleased one."""
    found = UNRELEASED.search(text)
    if found is None or re.search(r"^## \[%s\]" % re.escape(version), text, re.M):
        return text
    end = found.group(1)  # keep the file's own line endings
    return text[:found.start()] + "## [Unreleased]%s%s## [%s] - %s%s" % (end, end, version, today, end) + text[found.end():]


def set_version(root, version=None, today=None):
    given = version is not None
    if version is None:
        version = json.loads((root / MANIFESTS[0]).read_text(encoding="utf-8"))["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("version must look like 0.1.2, not " + version)
    updated = {}
    for name in MANIFESTS:
        text = (root / name).read_bytes().decode("utf-8")
        text, count = re.subn(r'("version": ")[^"]*(")', r"\g<1>" + version + r"\g<2>", text)
        if count != 1:
            raise ValueError("expected one version in %s, found %d" % (name, count))
        updated[name] = text
    changelog = root / CHANGELOG
    if given and changelog.is_file():
        text = changelog.read_bytes().decode("utf-8")
        notes = release_notes(text, version, today or datetime.date.today().isoformat())
        if notes != text:
            updated[CHANGELOG] = notes
    for name, text in updated.items():
        (root / name).write_bytes(text.encode("utf-8"))
    return version


def main(args):
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__.strip())
        return 2
    try:
        version = set_version(ROOT, *args)
    except ValueError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    print("%s is now the version in: %s" % (version, ", ".join(MANIFESTS)))
    if args:
        print("%s: the Unreleased section is now %s, unless it already had one." % (CHANGELOG, version))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
