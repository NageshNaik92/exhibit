"""Fingerprint the working tree, to tell whether files changed after a check."""
import hashlib
import os
import re
import subprocess
from pathlib import Path

UNAVAILABLE = "UNAVAILABLE"
EVIDENCE = ".evidence"
SKIP_DIRS = {EVIDENCE, ".git", "node_modules", "target", ".venv"}
MAX_FILES = 20000
GIT_TIMEOUT = 10
MIN_LENGTH = 12


class GitError(Exception):
    pass


def fingerprint(root):
    """Return 64 hex characters, or UNAVAILABLE. Ignores .evidence/."""
    return fingerprint_details(root)[0]


def fingerprint_details(root):
    """Return (fingerprint, partial). partial is True if files were left out."""
    root = Path(root)
    try:
        if _in_git(root):
            return _git_fingerprint(root), False
        return _plain_fingerprint(root)
    except (GitError, OSError):
        return UNAVAILABLE, False


def matches(recorded, current):
    """Compare a recorded fingerprint, which may be shortened, with the current one."""
    recorded = (recorded or "").lower()
    return bool(re.fullmatch(r"[0-9a-f]{%d,64}" % MIN_LENGTH, recorded)) and current.startswith(recorded)


def _git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        return subprocess.run(
            ("git",) + args, cwd=str(root), env=env, timeout=GIT_TIMEOUT,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(str(error))


def _git_output(root, *args):
    result = _git(root, *args)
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


def _git_fingerprint(root):
    digest = hashlib.sha256()
    head = _git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    if head.returncode == 0:
        base = "HEAD"
        _add(digest, head.stdout.strip())
    else:
        # No commits yet, so compare with Git's empty tree instead.
        base = _git_output(root, "hash-object", "-t", "tree", "--stdin").decode("ascii").strip()
        _add(digest, b"NOHEAD")
    # --full-index records the hash of each changed file, which covers binaries.
    _add(digest, _git_output(
        root, "diff", base, "--no-color", "--no-ext-diff", "--no-textconv", "--full-index",
        "--", ".", ":(exclude)" + EVIDENCE,
    ))
    untracked = _git_output(root, "ls-files", "--others", "--exclude-standard", "-z")
    for raw in sorted(name for name in untracked.split(b"\0") if name):
        if raw.split(b"/")[0] != EVIDENCE.encode("ascii"):
            _add(digest, raw)
            _add(digest, _content_hash(root / os.fsdecode(raw)))
    return digest.hexdigest()


def _plain_fingerprint(root):
    """Outside Git, use each file's path, size and modified time."""
    entries, partial = [], False
    for folder, dirs, files in os.walk(str(root)):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if len(entries) >= MAX_FILES:
                partial = True
                break
            path = Path(folder) / name
            try:
                info = path.lstat()
            except OSError:
                continue
            entries.append((path.relative_to(root).as_posix(), info.st_size, info.st_mtime_ns))
        if partial:
            break
    digest = hashlib.sha256()
    for entry in sorted(entries):
        _add(digest, repr(entry).encode("utf-8", "surrogatepass"))
    return digest.hexdigest(), partial


def _content_hash(path):
    digest = hashlib.sha256()
    try:
        if path.is_symlink():
            digest.update(os.fsencode(os.readlink(str(path))))
        elif path.is_file():
            with path.open("rb") as file:
                for block in iter(lambda: file.read(1 << 20), b""):
                    digest.update(block)
    except OSError:
        return b"unreadable"
    return digest.digest()


def _add(digest, data):
    # The length keeps neighbouring values from running together.
    digest.update(b"%d:" % len(data))
    digest.update(data)
