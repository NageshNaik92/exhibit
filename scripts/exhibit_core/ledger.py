"""Record what the agent actually ran and changed, one line of JSON per tool call.

Claude Code calls this after each tool call, so the agent doesn't decide what
goes in. Outputs are stored only as hashes.
"""
import datetime
import hashlib
import json
import os
import re
import time
from pathlib import Path

from .fingerprint import IGNORED, fingerprint, is_git_ignored
from .paths import evidence_dir

VERSION = 1
MAX_COMMAND = 2000
COMMAND_TOOLS = ("Bash", "PowerShell")
FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# Exhibit's records: the ledger, which the stop gate trusts, and the user's decisions, which the pre-commit hook trusts.
# Only Exhibit writes them. Text that names them, or Exhibit's own modules, marks a command or a file the agent wrote
# as touching them, so an acceptance from before it no longer counts.
ACCEPTED_FOLDER = "docs/testing/accepted/"
RECORDS = re.compile(r"\.ledger\b|testing[/\\]+accepted\b|exhibit_core", re.I)
RECORDS_REFUSED = ("Exhibit: only Exhibit writes %s. It's the record that the stop gate or the pre-commit hook trusts, so "
                   "this edit wasn't made. Only the user can accept unproved work, with /exhibit:accept and a reason.")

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
    """The PostToolUse and PostToolUseFailure hooks. Returns True if it said something, so nothing else may."""
    line = describe(event, root)
    if not line:
        return False
    path = ledger_path(root, event.get("session_id"))
    first = not path.exists()
    append(path, line)
    if line.get("prompt") and not line.get("evidence"):
        count_call(path, line["prompt"])
    said = False
    edited = bool(line.get("file_path") and line["changes_files"] and not line["file_path"].startswith(IGNORED))
    if first and not line["changes_files"]:
        # The gate uses this to tell whether later commands really changed anything.
        mark(path, "start", fingerprint=fingerprint(root))
    elif not first and edited:
        said = _say_if_stale(path, root, line["file_path"], event.get("hook_event_name") or "PostToolUse")
    if edited and not said:
        said = _say_criteria_first(path, root, line["file_path"], event.get("hook_event_name") or "PostToolUse")
    if line["changes_files"] and not str(line.get("file_path") or "").startswith(IGNORED):
        _freeze_criteria(path, root)
    return said


def _freeze_criteria(path, root):
    """At the first change to the project, record the criteria, so the gate can tell if they change silently later."""
    from .evidence import parse_criteria
    from .paths import task_dirs
    folders = task_dirs(evidence_dir(root))
    criteria = folders[0] / "CRITERIA.md" if folders else None
    if criteria is None or not criteria.is_file():
        return
    if any(line.get("event") == "criteria" and line.get("task") == folders[0].name for line in read(path)):
        return
    found = parse_criteria(criteria)
    mark(path, "criteria", task=folders[0].name, items={str(n): found.items[n] for n in found.numbers},
         changed=len(found.changed))


def _say_if_stale(path, root, changed, hook):
    """Tell the agent, once, that an edit made the evidence it wrote in this session out of date.

    The stop gate would find it anyway, but only when the agent says it's done. Telling it now saves a round trip.
    """
    from .paths import task_dirs
    folders = task_dirs(evidence_dir(root))
    evidence = folders[0] / "EVIDENCE.md" if folders else None
    if evidence is None or not evidence.is_file():
        return False
    written = evidence.stat().st_mtime
    started = _first_time(path)
    if started is None or written < started or written > time.time() - 2:
        return False  # from another session, or written at the same moment
    key = "%s@%d" % (folders[0].name, written)
    if any(line.get("event") == "stale_note" and line.get("evidence") == key for line in read(path)):
        return False
    mark(path, "stale_note", evidence=key)
    from .hookio import emit_note_to_agent
    emit_note_to_agent(hook, "Exhibit: you changed %s after writing %s/EVIDENCE.md, so that evidence is out of date. Run "
                             "the checks again and update it before you say the work is done." % (changed, folders[0].name))
    return True


FIRST_EDIT = ("Exhibit: this is the session's first edit to the project (%s), and no task is open: no task folder has a "
              "CRITERIA.md for this work. %s")  # never say it's only once: that reads as leave to retry


def before_edit(event, root):
    """The PreToolUse hook, before Edit and Write: at the session's first edit to the project, with no task open, say so
    once, before the edit lands. With gate mode block, the edit is refused with that reason, so the agent starts the
    task and makes it again. With warn, it's only a note. Cheap checks first: this runs before every edit.
    """
    given = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    name = given.get("file_path") or given.get("notebook_path")
    if not isinstance(name, str) or not name:
        return
    inside = _relative(Path(os.path.realpath(os.path.join(str(root), name))), root)
    path = ledger_path(root, event.get("session_id"))
    if _guard_records(event, given, inside, root, path):
        return
    if inside is None or inside.startswith(IGNORED) or _relative(Path(root) / inside, evidence_dir(root)) is not None:
        return  # outside the project, or the task's own files
    try:
        if b'"criteria_note"' in path.read_bytes():
            return  # said already
    except OSError:
        pass
    if _task_open(path, root) or is_git_ignored(root, inside):
        return
    mark(path, "criteria_note", file=inside, before=True)
    from . import config
    from .hookio import emit_note_to_agent, emit_pre_deny
    if config.settings(root)[0]["gate"]["mode"] == "warn":
        emit_note_to_agent("PreToolUse", FIRST_EDIT % (inside, "Before your next edit, load the exhibit skill, start the task "
                                                                "and write CRITERIA.md, then check this change against it."))
    else:
        emit_pre_deny(FIRST_EDIT % (inside, "So this edit wasn't made. Load the exhibit skill, start the task and write "
                                            "CRITERIA.md, then make the edit again."))


def _guard_records(event, given, inside, root, path):
    """Refuse an edit to Exhibit's records, and note an edit whose text names them. Returns True if it refused."""
    from .hookio import emit_pre_deny
    if inside is not None and is_record(inside, root):
        mark(path, "records_touch", file=inside, refused=True)
        emit_pre_deny(RECORDS_REFUSED % inside)
        return True
    text = " ".join(str(given.get(key) or "") for key in ("content", "new_string", "new_source"))
    text += " ".join(str(edit.get("new_string") or "") for edit in given.get("edits") or [] if isinstance(edit, dict))
    if RECORDS.search(text):
        mark(path, "records_touch", file=inside or str(given.get("file_path") or given.get("notebook_path")))
    return False


def is_record(inside, root):
    """Return True for a project path in the ledger folder or the user's decisions."""
    inside = inside.replace("\\", "/")
    ledger_folder = evidence_dir(root).relative_to(root).as_posix().rstrip("/") + "/.ledger/"
    return inside.startswith(ledger_folder) or inside + "/" == ledger_folder or inside.startswith(ACCEPTED_FOLDER)


def touches_records(line, root):
    """Return True if a ledger line is the agent touching Exhibit's records, or writing text that names them."""
    if line.get("event") == "records_touch":
        return True
    name = line.get("file_path")
    if isinstance(name, str) and line.get("tool") in FILE_TOOLS and is_record(name, root):
        return True
    command = line.get("command")
    return isinstance(command, str) and bool(RECORDS.search(command))


def _task_open(path, root):
    """Open means a task folder with CRITERIA.md that was made in this session or has no EVIDENCE.md yet."""
    from .paths import latest_task, task_dirs
    evidence = evidence_dir(root)
    started = _first_time(path)  # nothing recorded yet: only a folder made in this minute is this session's
    new = latest_task(evidence, since=time.time() if started is None else started)
    return any((folder / "CRITERIA.md").is_file() and (folder == new or not (folder / "EVIDENCE.md").is_file())
               for folder in task_dirs(evidence)[:5])


def _say_criteria_first(path, root, changed, hook):
    """At the session's first edit to the project, tell the agent once if no task is open, so criteria come before the work.

    Only a note: the stop gate decides. Agents often edit first and find the method only when the gate sends them back,
    which costs turns. Where the hook before edits ran, it has said this already, before the edit.
    """
    lines = read(path)
    if sum(1 for line in lines if line.get("file_path") and line.get("changes_files")
           and not str(line["file_path"]).startswith(IGNORED)) != 1:
        return False  # not the first edit
    if any(line.get("event") == "criteria_note" for line in lines) or _task_open(path, root):
        return False
    mark(path, "criteria_note", file=changed)
    from .hookio import emit_note_to_agent
    emit_note_to_agent(hook, "Exhibit: you changed %s before writing this task's criteria. Before your next edit, load the "
                             "exhibit skill: start the task and write CRITERIA.md, then check this change against it." % changed)
    return True


def _first_time(path):
    try:
        with open(str(path), encoding="utf-8") as file:
            first = json.loads(file.readline())
        return datetime.datetime.fromisoformat(first["ts"]).timestamp()
    except (OSError, ValueError, KeyError, TypeError):
        return None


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
        if details and event.get("prompt_id"):
            details["prompt"] = str(event["prompt_id"])[:100]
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
    from . import masking
    details = {"command": masking.mask(command, masking.team_patterns(root))[:MAX_COMMAND], "exit_code": None}
    if event.get("prompt_id"):
        details["prompt"] = str(event["prompt_id"])[:100]
    if failed:
        error = str(event.get("error") or "")
        code = re.match(r"(?:Error: )?Exit code (-?\d+)", error)
        details["exit_code"] = int(code.group(1)) if code else None
        if not event.get("is_interrupt"):  # the user pressed Esc, so the command didn't fail
            details["failed"] = True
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
        # Writing evidence isn't changing code, but a check that failed before it may pass after it.
        return {"file_path": inside, "changes_files": False, "evidence": True}
    try:
        content = _hash(path.read_bytes())
    except OSError:
        content = None
    if inside is not None and is_git_ignored(root, inside):
        # Git ignores it, so the fingerprint leaves it out: it isn't a change that needs proof.
        return {"file_path": inside, "post_sha256": content, "changes_files": False, "ignored": True}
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


KEEP_PROMPTS = 3  # requests whose counts are kept: a late hook from the one before still counts there


def count_call(path, prompt):
    """Add one to the request's count of commands and edits, kept beside the ledger, so nothing reads the whole ledger."""
    def add(counts):
        if prompt in counts:
            counts[prompt]["calls"] += 1
        else:  # the first call of a request, or a count kept from before this existed: count the ledger once
            lines = read(path)
            counts[prompt] = {"calls": max(1, sum(1 for line in lines if "tool" in line and line.get("prompt") == prompt
                                                  and not line.get("evidence"))),  # this call is in it
                              "told": sorted({line["limit"] for line in lines if line.get("event") == "limit"
                                              and line.get("prompt") == prompt and isinstance(line.get("limit"), str)})}
        return counts[prompt]["calls"]
    return _counts(path, add)


def claim(path, prompt, limit):
    """Return (calls in the request, True the first time only) for telling the agent about a limit once."""
    def take(counts):
        mine = counts.setdefault(prompt, {"calls": 0, "told": []})
        first = limit not in mine["told"]
        if first:
            mine["told"].append(limit)
        return mine["calls"], first
    return _counts(path, take)


def read_counts(path):
    """The kept counts by request, without waiting: {prompt: {"calls": n, "told": [limits]}}."""
    try:
        return json.loads(path.with_suffix(".calls.json").read_text(encoding="utf-8")).get("prompts", {})
    except (OSError, ValueError, AttributeError):
        return {}


def _counts(path, change):
    """Change the counts file while other hooks wait, and return what change returns."""
    counts_path = path.with_suffix(".calls.json")
    handle = os.open(str(counts_path), os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
    try:
        _lock(handle, True)
        try:
            raw = b""
            while True:
                part = os.read(handle, 65536)
                if not part:
                    break
                raw += part
            try:
                counts = json.loads(raw.decode("utf-8")) if raw else {}
                order = list(counts.get("order", []))
                counts = counts.get("prompts", {})
            except (ValueError, AttributeError):
                counts, order = {}, []
            result = change(counts)
            for prompt in counts:
                if prompt not in order:
                    order.append(prompt)
            for old in order[:-KEEP_PROMPTS]:
                counts.pop(old, None)
            data = json.dumps({"order": order[-KEEP_PROMPTS:], "prompts": counts}).encode("utf-8")
            os.lseek(handle, 0, os.SEEK_SET)
            os.write(handle, data)
            os.ftruncate(handle, len(data))
        finally:
            _lock(handle, False)
    finally:
        os.close(handle)
    return result


def _lock(handle, on):
    if os.name == "nt":
        import msvcrt
        far = 1 << 30
        position = os.lseek(handle, 0, os.SEEK_CUR)
        os.lseek(handle, far, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_LOCK if on else msvcrt.LK_UNLCK, 1)
        os.lseek(handle, position, os.SEEK_SET)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX if on else fcntl.LOCK_UN)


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
