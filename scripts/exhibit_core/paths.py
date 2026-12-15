"""Find the repo root, the evidence folder and the task folders."""
import re
import subprocess
import time
from pathlib import Path

TASK_NAME = re.compile(r"\d{8}-\d{4}-[a-z0-9-]+")
TIME_LENGTH = len("YYYYMMDD-HHMM")


def repo_root(cwd):
    """Return the top folder of the Git repo, or cwd if there isn't one."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return Path(cwd)
    top = out.stdout.decode("utf-8", "replace").strip()
    return Path(top) if out.returncode == 0 and top else Path(cwd)


def evidence_dir(root, config=None):
    """The private evidence folder: .evidence, unless exhibit.yml says otherwise."""
    if config is None:
        from .config import evidence_dir_name
        return Path(root) / evidence_dir_name(root)
    return Path(root) / (config.get("evidence_dir") or ".evidence")


def task_dirs(evidence):
    """Return the task folders, newest first."""
    evidence = Path(evidence)
    if not evidence.is_dir():
        return []
    folders = [p for p in evidence.iterdir() if TASK_NAME.fullmatch(p.name) and p.is_dir()]
    # Folders made in the same minute are ordered by when they last changed.
    return sorted(folders, key=lambda p: (p.name[:TIME_LENGTH], p.stat().st_mtime), reverse=True)


def latest_task(evidence, since=None):
    """Return the newest task folder, or None.

    since is a Unix time. Folder names only record the minute, so a folder made
    in the same minute as since counts as made after it.
    """
    for folder in task_dirs(evidence):
        if since is None or _created(folder) + 60 > since:
            return folder
    return None


def _created(folder):
    try:
        return time.mktime(time.strptime(folder.name[:TIME_LENGTH], "%Y%m%d-%H%M"))
    except (ValueError, OverflowError):
        return folder.stat().st_mtime
