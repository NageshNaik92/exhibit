"""Fingerprint the project's files, to tell whether they changed after a check.

Only the files count, not the commit, so committing them doesn't change it.
"""
import hashlib
import os
import re
import subprocess
from pathlib import Path

UNAVAILABLE = "UNAVAILABLE"
# Exhibit writes its own records here, so they don't count as changes.
IGNORED = (".evidence/", "docs/.gitignore", "exhibit.yml", "exhibit.yaml", "exhibit.json", "exhibit.local.yml", "docs/testing/", "docs/architecture/Architecture.", "docs/architecture/images/",
           "docs/deployment/Deployment.", "docs/deployment/images/")
SKIP_DIRS = {".git", "node_modules", "target", ".venv"}
MAX_FILES = 20000
GIT_TIMEOUT = 10
MIN_LENGTH = 12


class GitError(Exception):
    pass


def fingerprint(root):
    """Return 64 hex characters, or UNAVAILABLE."""
    return fingerprint_details(root)[0]


def fingerprint_details(root):
    """Return (fingerprint, partial). partial is True if files were left out."""
    root = Path(root)
    try:
        ignored = ignored_for(root)
        if _in_git(root):
            return _git_fingerprint(root, ignored), False
        return _plain_fingerprint(root, ignored)
    except (GitError, OSError):
        return UNAVAILABLE, False


def ignored_for(root):
    """What doesn't count, including the evidence folder if exhibit.yml moves it."""
    from .config import evidence_dir_name
    folder = evidence_dir_name(root).rstrip("/") + "/"
    return IGNORED if folder in IGNORED else IGNORED + (folder,)


def is_git_ignored(root, path):
    """Return True only if Git says the file is ignored, so it's outside the fingerprint. Any doubt is False."""
    try:
        return _git(root, "check-ignore", "-q", "--", path).returncode == 0
    except GitError:
        return False


def matches(recorded, current):
    """Compare a recorded fingerprint, which may be shortened, with the current one."""
    recorded = (recorded or "").lower()
    return bool(re.fullmatch(r"[0-9a-f]{%d,64}" % MIN_LENGTH, recorded)) and current.startswith(recorded)


def _git(root, *args, data=b""):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        return subprocess.run(
            ("git",) + args, cwd=str(root), env=env, timeout=GIT_TIMEOUT,
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(str(error))


def _git_output(root, *args, data=b""):
    result = _git(root, *args, data=data)
    if result.returncode != 0:
        raise GitError("git %s failed" % args[0])
    return result.stdout


def _in_git(root):
    # A repo that Git can't read must not be mistaken for a plain folder.
    has_git_dir = any((folder / ".git").exists() for folder in [root.resolve()] + list(root.resolve().parents))
    if not has_git_dir:
        return False
    if _git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        raise GitError("git can't read this repo")
    return True


def _git_fingerprint(root, ignored=IGNORED):
    """Hash every file's path, mode and content, as if it were all committed now."""
    return _git_digest(_git_files(root, ignored))


def _git_digest(files):
    digest = hashlib.sha256()
    for path, (mode, content) in sorted(files.items()):
        _add(digest, path)
        _add(digest, mode)
        _add(digest, content)
    return digest.hexdigest()


def _git_files(root, ignored=IGNORED):
    """Return {path: (mode, content hash)} for every file that counts, as if it were all committed now."""
    files = {}
    for entry in _split(_git_output(root, "ls-files", "--stage", "-z")):
        details, path = entry.split(b"\t", 1)
        mode, content, _ = details.split(b" ")
        files[path] = (mode, content)
    changed = {}
    raw = iter(_split(_git_output(root, "diff-files", "--raw", "--no-renames", "-z")))
    for details in raw:
        path, (_, mode, _, _, status) = next(raw), details.split(b" ")
        if status == b"D":
            files.pop(path, None)
        elif status != b"U":  # a conflicted file is listed again as M
            changed[path] = mode
    for path in _split(_git_output(root, "ls-files", "--others", "--exclude-standard", "-z")):
        changed[path] = _mode(root / os.fsdecode(path))
    files.update(_current(root, {path: mode for path, mode in changed.items() if _counts(path, ignored)}))
    return {path: value for path, value in files.items() if _counts(path, ignored)}


def _current(root, changed):
    """Return {path: (mode, content hash)} for files that Git hasn't recorded yet."""
    found, regular = {}, []
    for path, mode in changed.items():
        full = root / os.fsdecode(path)
        if mode == b"120000":
            target = os.fsencode(os.readlink(str(full)))
            found[path] = (mode, hashlib.sha1(b"blob %d\0" % len(target) + target).hexdigest().encode("ascii"))
        elif full.is_dir():  # a submodule, or another repo inside this one
            found[path] = (mode, _git(full, "rev-parse", "HEAD").stdout.strip())
        elif b"\n" in path or not full.is_file():
            found[path] = (mode, b"unreadable")
        else:
            regular.append(path)
    # Git hashes them, so that line endings are treated the way a commit treats them.
    hashes = _git_output(root, "hash-object", "--stdin-paths", data=b"".join(p + b"\n" for p in regular)).split()
    if len(hashes) != len(regular):
        raise GitError("git couldn't hash every file")
    found.update((path, (changed[path], content)) for path, content in zip(regular, hashes))
    return found


def _split(output):
    return [part for part in output.split(b"\0") if part]


def _counts(path, ignored=IGNORED):
    return not path.startswith(tuple(prefix.encode("utf-8") for prefix in ignored))


def _mode(path):
    """The mode that Git would record for a new file."""
    if path.is_symlink():
        return b"120000"
    executable = os.name != "nt" and path.is_file() and path.stat().st_mode & 0o100
    return b"100755" if executable else b"100644"


def _plain_fingerprint(root, ignored=IGNORED):
    """Outside Git, use each file's path, size and modified time."""
    entries, partial = _plain_files(root, ignored)
    digest = hashlib.sha256()
    for entry in sorted(entries):
        _add(digest, repr(entry).encode("utf-8", "surrogatepass"))
    return digest.hexdigest(), partial


def _plain_files(root, ignored=IGNORED):
    """Return ([(path, size, modified time)], partial) for the files that count."""
    entries, partial = [], False
    for folder, dirs, files in os.walk(str(root)):
        relative = Path(folder).relative_to(root).as_posix() + "/"
        prefix = "" if relative == "./" else relative
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and prefix + d + "/" not in ignored)
        for name in sorted(files):
            if len(entries) >= MAX_FILES:
                partial = True
                break
            if (prefix + name).startswith(ignored):
                continue
            path = Path(folder) / name
            try:
                info = path.lstat()
            except OSError:
                continue
            entries.append((path.relative_to(root).as_posix(), info.st_size, info.st_mtime_ns))
        if partial:
            break
    return entries, partial


def _add(digest, data):
    # The length keeps neighbouring values from running together.
    digest.update(b"%d:" % len(data))
    digest.update(data)
