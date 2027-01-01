"""Record a live session's hook calls, so it can become a replay test. Only for people working on Exhibit.

Set EXHIBIT_RECORD to a folder before starting Claude Code. Each hook call then adds one line to <folder>/<session>.jsonl:
what Claude Code sent, what Exhibit answered, and the project's text files that changed since the last call (all of them
the first time). Secrets in known formats are masked. Nothing is sent anywhere. tests/record_replay.py turns the file into
a replay test. Read it before you commit it: it holds the project's files and command output.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path

from .masking import mask

SKIP = {".git", "node_modules", ".venv", "venv", "target", "__pycache__", ".ledger", ".pytest_cache"}
MOST_BYTES = 200_000  # bigger files aren't kept
MOST_FILES = 2000
# Files that hold secrets whole, in formats masking can't know: never copied.
SECRET_FILES = re.compile(r"^(?:\.env(?:\..*)?|.*\.(?:pem|key|p12|pfx|jks|keystore)|id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?"
                          r"|\.netrc|\.pgpass|credentials(?:\.json)?)$", re.I)


def save(folder, event, answer, root):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:100]
    state_path = folder / (name + ".files.json")
    try:
        before = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        before = {}
    now, texts = _files(Path(root))
    changed = {path: texts[path] for path, digest in now.items() if before.get(path) != digest}
    changed.update({path: None for path in before if path not in now})  # deleted
    line = {"time": round(time.time(), 3), "root": str(root), "event": event, "answer": answer or {}, "write": changed}
    with open(str(folder / (name + ".jsonl")), "a", encoding="utf-8") as file:
        file.write(json.dumps(_masked(line), ensure_ascii=False) + "\n")
    state_path.write_text(json.dumps(now), encoding="utf-8")


def _masked(value):
    """Mask each piece of text on its own, so the JSON around it stays whole."""
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {key: _masked(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_masked(item) for item in value]
    return value


def _files(root):
    digests, texts = {}, {}
    for top, folders, names in os.walk(str(root)):
        folders[:] = sorted(f for f in folders if f not in SKIP)
        for name in sorted(names):
            if SECRET_FILES.match(name):
                continue
            path = Path(top) / name
            try:
                if path.stat().st_size > MOST_BYTES:
                    continue
                data = path.read_bytes()
                text = data.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            relative = path.relative_to(root).as_posix()
            digests[relative], texts[relative] = hashlib.sha256(data).hexdigest(), text
            if len(digests) >= MOST_FILES:
                return digests, texts
    return digests, texts
