"""Exhibit core library (standard library only)."""
import json
from pathlib import Path

# scripts/set_version.py keeps the version the same in every plugin manifest.
MANIFEST = Path(__file__).resolve().parents[2] / ".claude-plugin" / "plugin.json"


def _read_version():
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "unknown"


__version__ = _read_version()
