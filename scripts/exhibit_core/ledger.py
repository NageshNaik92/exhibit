"""Record what the agent actually ran and changed, one line of JSON per tool call.

Claude Code calls this after each tool call, so the agent doesn't decide what
goes in. Outputs are stored only as hashes.
"""
import datetime
import hashlib
import json
import os
import re
from pathlib import Path

from .fingerprint import fingerprint
from .paths import evidence_dir

VERSION = 1
MAX_COMMAND = 2000
COMMAND_TOOLS = ("Bash", "PowerShell")
FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")

# Only commands that are sure to change files. Missing one is better than calling a read-only command a change.
CHANGES = re.compile(
    r"""(?:^|[;&|({\n]|\b(?:sudo|then|do|else)\s)\s*(?:
        dbt\s(?:.*\s)?(?:run|build|seed|snapshot)\b
      | git\s(?:-\S+\s+(?:\S+\s+)?)*(?:commit|merge|rebase|checkout|switch|restore|reset|apply|am|pull|stash(?!\s+(?:list|show))|cherry-pick|revert|rm|mv)\b
      | sed\s(?:.*\s)?-[a-zA-Z]*i
      | (?:mv|rm|cp|tee|touch|patch)\s
      | (?:npm|pnpm|yarn|bun)\s+(?:install|ci|add|remove|run\s+build)\b
      | (?:\S*python\S*\s+-m\s+|py\s+(?:-\S+\s+)*-m\s+)?pip3?\s+(?:install|uninstall)\b
      | (?:Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Move-Item|Copy-Item|Rename-Item)\b
    )""", re.VERBOSE | re.IGNORECASE)
REDIRECT = re.compile(r"(?<![-=<])>{1,2}\s*(\"[^\"]*\"|'[^']*'|[^\s;&|()<>]+)")
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^\s*\3\s*$", re.S | re.M)
QUOTED = re.compile(r"(>\s*)?(\"(?:\\.|[^\"\\])*\"|'[^']*')", re.S)


def record(event, root):
    """The PostToolUse and PostToolUseFailure hooks."""
    line = describe(event, root)
    if not line:
        return
    path = ledger_path(root, event.get("session_id"))
    first = not path.exists()
    append(path, line)
    if first and not line["changes_files"]:
        # The gate uses this to tell whether later commands really changed anything.
        mark(path, "start", fingerprint=fingerprint(root))


def mark(path, event, **details):
    """Add a line about something other than a tool call."""
    append(path, dict({"v": VERSION, "ts": now(), "event": event}, **details))


def ledger_path(root, session):
    name = re.sub(r"[^A-Za-z0-9_-]", "_", str(session or "unknown"))[:100]
    return evidence_dir(root) / ".ledger" / (name + ".jsonl")


def describe(event, root):
    """Return the ledger line for a tool call, or None if there's nothing to record."""
    tool, given = event.get("tool_name"), event.get("tool_input")
    given = given if isinstance(given, dict) else {}
    failed = event.get("hook_event_name") == "PostToolUseFailure"
    if tool in COMMAND_TOOLS:
        details = _command(event, given, failed, root)
    elif tool in FILE_TOOLS and not failed:
        details = _file(given, root)
    else:
        details = None
    if details is None:
        return None
    line = {"v": VERSION, "ts": now(), "session": event.get("session_id"), "tool": tool}
    if event.get("agent_id"):
        line["agent"] = event["agent_id"]
    line.update(details)
    return line


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def _command(event, given, failed, root):
    command = given.get("command")
    if not isinstance(command, str):
        return None
    details = {"command": command[:MAX_COMMAND], "exit_code": None}
    if failed:
        error = str(event.get("error") or "")
        code = re.match(r"(?:Error: )?Exit code (-?\d+)", error)
        details["exit_code"] = int(code.group(1)) if code else None
        details["output_bytes"] = len(_bytes(error))
    else:
        response = event.get("tool_response")
        response = response if isinstance(response, dict) else {"stdout": response}
        out, err = _bytes(response.get("stdout")), _bytes(response.get("stderr"))
        if given.get("run_in_background") or response.get("backgroundTaskId"):
            details["background"] = True  # still running, so there's no exit code yet
        elif not response.get("interrupted") and not response.get("returnCodeInterpretation"):
            details["exit_code"] = 0  # a failing command is reported as PostToolUseFailure
        details.update(stdout_sha256=_hash(out), stderr_sha256=_hash(err), output_bytes=len(out) + len(err))
    details["changes_files"] = changes_files(command, root)
    return details


def _file(given, root):
    name = given.get("file_path") or given.get("notebook_path")
    if not isinstance(name, str) or not name:
        return None
    path = Path(os.path.realpath(os.path.join(str(root), name)))
    inside = _relative(path, root)
    if inside is not None and _relative(path, evidence_dir(root)) is not None:
        return None  # writing evidence isn't changing code
    try:
        content = _hash(path.read_bytes())
    except OSError:
        content = None
    return {"file_path": inside or path.as_posix(), "post_sha256": content, "changes_files": inside is not None}


def _relative(path, folder):
    """Return path from folder, with forward slashes, or None if it's somewhere else."""
    try:
        relative = os.path.relpath(str(path), os.path.realpath(str(folder)))
    except ValueError:  # another drive on Windows
        return None
    return None if relative.split(os.sep)[0] == os.pardir else Path(relative).as_posix()


def changes_files(command, root=None):
    """Return True if a command is sure to change files in the project."""
    text = unquoted(command)
    if CHANGES.search(text):
        return True
    return any(_in_project(target.strip("\"'"), root) for target in REDIRECT.findall(text))


def unquoted(command):
    """Remove text that isn't part of the command itself, but keep the files that output goes to."""
    text = HEREDOC.sub(r"\1", command)
    return QUOTED.sub(lambda found: found.group(0) if found.group(1) else '""', text)


def _in_project(target, root):
    """Return True if output sent to target ends up in a project file."""
    if not target or target[0] in "$&~" or target.lower() == "nul" or ".evidence/" in target:
        return False
    if root is not None and evidence_dir(root).relative_to(root).as_posix() + "/" in target.replace("\\", "/"):
        return False  # output saved as evidence
    if os.name == "nt":
        target = re.sub(r"^/([a-zA-Z])/", r"\1:/", target)  # how Git Bash writes C:/
    if not re.match(r"/|[a-zA-Z]:", target):
        return True
    return root is not None and not target.startswith("/dev/") and _relative(Path(target), root) is not None


def append(path, line):
    """Add one line, even if other processes are adding theirs."""
    folder = path.parent
    if not folder.is_dir():
        folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Created by Exhibit. Raw logs are never shared.\n*\n", encoding="utf-8")
    data = (json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8", "replace")
    handle = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0), 0o600)
    try:
        if os.name == "nt":
            _write_locked(handle, data)
        else:
            os.write(handle, data)
    finally:
        os.close(handle)


def _write_locked(handle, data):
    """Windows finds the end of the file and writes to it in two steps, so keep others out meanwhile."""
    import msvcrt
    far = 1 << 30  # a place that's never written to
    os.lseek(handle, far, os.SEEK_SET)
    msvcrt.locking(handle, msvcrt.LK_LOCK, 1)
    try:
        os.write(handle, data)
    finally:
        os.lseek(handle, far, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)


def read(path):
    """Return the lines of a ledger, leaving out any that can't be read."""
    lines = []
    try:
        data = Path(path).read_bytes()
    except OSError:
        return lines
    for raw in data.split(b"\n"):
        try:
            line = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(line, dict):
            lines.append(line)
    return lines


def _bytes(value):
    if value is None:
        return b""
    return (value if isinstance(value, str) else json.dumps(value)).encode("utf-8", "surrogatepass")


def _hash(data):
    return hashlib.sha256(data).hexdigest()
