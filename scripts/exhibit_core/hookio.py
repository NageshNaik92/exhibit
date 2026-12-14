"""Read what Claude Code sends to a hook, and answer it.

A hook must never get in the way of the user's work, so every error ends in
exit code 0.
"""
import json
import os
import sys
from pathlib import Path


def read_stdin_json(max_bytes=50_000_000):
    """Return the hook's input, or {} if it can't be read."""
    try:
        data = sys.stdin.buffer.read(max_bytes + 1)
        value = json.loads(data.decode("utf-8")) if len(data) <= max_bytes else {}
    except (OSError, ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def project_root(event):
    """Return the top folder of the project that the session was started in.

    The agent's current folder can change, so it's only used if there's nothing better.
    """
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd())
    # Looking for .git is much faster than starting Git, and this runs after every tool call.
    for folder in [start] + list(start.parents):
        if (folder / ".git").exists():
            return folder
    return start


def emit_block(reason):
    """Tell Claude to keep working, and why."""
    _emit({"decision": "block", "reason": reason})


def emit_allow(note=None):
    """Let Claude stop. The note is shown to the user."""
    if note:
        _emit({"systemMessage": note})


def safe_main(function):
    """Run a hook. If it fails, leave a short note and carry on."""
    try:
        function()
    except Exception as error:  # whatever goes wrong here, the user's work comes first
        try:
            print("exhibit: hook skipped (%s: %s)" % (type(error).__name__, str(error)[:200]), file=sys.stderr)
        except (OSError, ValueError):
            pass
    return 0


def _emit(answer):
    sys.stdout.write(json.dumps(answer) + "\n")  # ASCII only, so the console's encoding doesn't matter
    sys.stdout.flush()
