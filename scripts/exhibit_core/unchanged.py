"""Tell whether anything has changed since a check ran, so it needn't run again.

Only exact facts count. PATH is the same, and every project file is byte-for-byte the same, apart from the evidence folder, the test rounds
and the built documents. No ledger in the project shows an edit or a command that changes files since then. Without a
ledger, nothing records what ran, so nothing is skipped. A database can change while no file does, so a command that
talks to one always runs again.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import fingerprint as prints

BUILT = ("docs/testing/Test-Cases.xlsx", "docs/testing/Test-Report.md", "docs/architecture/Architecture.docx",
         "docs/deployment/Deployment.docx")
DATABASE = re.compile(r"(?<![\w.-])(dbt|psql|snowsql|snow|bq|sqlcmd|mysql|mariadb|duckdb|sqlite3|databricks|spark-sql|"
                      r"clickhouse(-client)?|trino|presto|beeline|sqlplus|sqlite-utils|usql)(?![\w-])", re.I)
SAME_TIME = 2  # seconds: a ledger line this close to the check may be about it


def state(root):
    """A hash of every project file that a check could read, and of PATH, or None if it can't be worked out.

    PATH counts because it decides which program a command runs: installing a tool can change a result.
    """
    from .config import evidence_dir_name
    root = Path(root)
    ignored = (evidence_dir_name(root).rstrip("/") + "/", "docs/testing/rounds/") + BUILT
    try:
        if prints._in_git(root):
            found = prints._git_fingerprint(root, ignored)
        else:
            found, partial = prints._plain_fingerprint(root, ignored)
            if partial:
                return None
    except (prints.GitError, OSError):
        return None
    return found and hashlib.sha256(("%s\0%s" % (found, os.environ.get("PATH", ""))).encode("utf-8")).hexdigest()


def nothing_since(root, when):
    """Return True only if a ledger exists and none shows an edit or a file-changing command after when (Unix time)."""
    from .paths import evidence_dir
    folder = evidence_dir(root)
    ledgers = sorted((folder / ".ledger").glob("*.jsonl"))
    if not ledgers:
        return False
    inside = folder.relative_to(Path(root)).as_posix().rstrip("/") + "/"
    for path in ledgers:
        try:
            if path.stat().st_mtime < when - SAME_TIME:
                continue
            raw = path.read_bytes()
        except OSError:
            return False
        for text in raw.split(b"\n"):
            try:
                line = json.loads(text.decode("utf-8"))
            except ValueError:
                continue
            if not isinstance(line, dict) or not line.get("changes_files") or _time(line) < when - SAME_TIME:
                continue
            if not str(line.get("file_path") or "").startswith(inside):
                return False
    return True


def can_skip(root, command, recorded, when):
    """Return True if a check of this command, which ran at when with the files at recorded, needn't run again."""
    return bool(recorded) and not DATABASE.search(command) and recorded == state(root) and nothing_since(root, when)


def _time(line):
    import datetime
    try:
        return datetime.datetime.fromisoformat(line["ts"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return time.time()  # can't tell when, so treat it as just now
