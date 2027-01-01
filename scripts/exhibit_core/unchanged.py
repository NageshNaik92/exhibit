"""Tell whether anything has changed since a check ran, so it needn't run again.

Only exact facts count. PATH is the same, and every project file is byte-for-byte the same, apart from the evidence folder, the test rounds
and the built documents. No ledger in the project shows an edit or a command that changes files since then. Without a
ledger, nothing records what ran, so nothing is skipped. A database can change while no file does, so a command that
talks to one always runs again.

A check can say which files it reads, in exhibit.yml or its criterion's [reads: ...]. Then only those files, PATH and
the commands run since count: an edit elsewhere, such as to the README, doesn't make it run again.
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
    return snapshot(root)[0]


def snapshot(root):
    """Return (state, {file: what it holds}), or (None, None) if they can't be worked out."""
    from .config import evidence_dir_name
    root = Path(root)
    ignored = (evidence_dir_name(root).rstrip("/") + "/", "docs/testing/rounds/") + BUILT
    try:
        if prints._in_git(root):
            files = prints._git_files(root, ignored)
            found = prints._git_digest(files)
            files = {os.fsdecode(path): "%s %s" % (mode.decode(), content.decode()) for path, (mode, content) in files.items()}
        else:
            entries, partial = prints._plain_files(root, ignored)
            if partial:
                return None, None
            found = prints._plain_fingerprint(root, ignored)[0]
            files = {path: "%d %d" % (size, modified) for path, size, modified in entries}
    except (prints.GitError, OSError):
        return None, None
    if not found:
        return None, None
    return hashlib.sha256(("%s\0%s" % (found, _path())).encode("utf-8")).hexdigest(), files


def _path():
    return os.environ.get("PATH", "")


def saved_files(files):
    """What's saved for a check that says what it reads, to compare with later."""
    return {"path": hashlib.sha256(_path().encode("utf-8")).hexdigest(), "files": files}


def reads_match(path, reads):
    """Return True if a project file is one that a check reads. A pattern takes * within a folder, ** across folders and
    ? for one character; a path with no pattern also covers everything under it."""
    return any(_pattern(read).match(path) for read in reads)


def _pattern(read):
    read = read.strip().replace("\\", "/")
    read = "**" if read in (".", "./") else read[2:] if read.startswith("./") else read
    if not any(c in read for c in "*?"):
        return re.compile(re.escape(read.rstrip("/")) + "(?:/.*)?$")
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", read)
    text = "".join({"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}.get(part, re.escape(part)) for part in parts)
    return re.compile(text + "$")


def can_skip_reading(root, command, reads, saved, when):
    """Return True if a check that reads only these files, and ran at when with the files saved, needn't run again.

    None of them may differ, PATH must be the same, and since then the ledger may show edits but no command that
    changed files, which could have changed any file. The team or the criterion says what the check reads.
    """
    if not reads or not isinstance(saved, dict) or not isinstance(saved.get("files"), dict) or DATABASE.search(command):
        return False
    _, files = snapshot(root)
    if files is None or saved.get("path") != saved_files({})["path"]:
        return False
    before = saved["files"]
    if any(reads_match(path, reads) for path in set(before) | set(files) if before.get(path) != files.get(path)):
        return False
    return _only_edits_since(root, when, reads)


def _only_edits_since(root, when, reads):
    """Return True only if a ledger exists, and since when it shows no command that changed files and no edit to a file
    the check reads, Git-ignored ones included, which the file list leaves out."""
    from .paths import evidence_dir
    ledgers = sorted((evidence_dir(root) / ".ledger").glob("*.jsonl"))
    if not ledgers:
        return False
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
            if not isinstance(line, dict) or "tool" not in line or _time(line) < when - SAME_TIME:
                continue
            changed = str(line.get("file_path") or "")
            if line.get("changes_files") and not changed:
                return False  # a command
            if changed and (line.get("changes_files") or line.get("ignored")) and reads_match(changed, reads):
                return False
    return True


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
