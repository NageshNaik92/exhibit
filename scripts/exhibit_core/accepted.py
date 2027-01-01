"""The user's way past the stop gate: /exhibit:accept <why>.

Claude Code calls this only when the user types the command, so the agent can't
accept its own work. The decision is recorded in docs/testing/accepted/, where
the team can see it. The gate itself only trusts the private ledger.
"""
import datetime
import json

from . import gate, hookio, ledger, testdocs
from .fingerprint import UNAVAILABLE, fingerprint, matches
from .rounds import git_output, record_name, user_name

COMMAND = "exhibit:accept"
MAX_REASON = 500
TRY = "Type /exhibit:accept followed by why, for example: /exhibit:accept I checked the totals by hand"


def accept(event, root):
    """The UserPromptExpansion hook."""
    if event.get("command_name") != COMMAND:
        return
    try:
        _accept(event, root)
    except Exception as error:  # the user must know that it didn't work
        hookio.emit_block("Exhibit couldn't record this, so nothing was accepted (%s: %s)." % (type(error).__name__, str(error)[:300]))


def _accept(event, root):
    path = ledger.ledger_path(root, event.get("session_id"))
    lines, current = ledger.read(path), fingerprint(root)
    if not gate.work(lines, root) or gate.unchanged(lines, current):
        hookio.emit_block("There's nothing to accept: the agent hasn't changed any project files in this session. Nothing was recorded.")
        return
    if gate.is_accepted(lines, root, current):
        hookio.emit_block("You've already accepted this work, and no files have changed since. Nothing new was recorded.")
        return
    found = gate.problems(root, lines, current)
    if not found:
        hookio.emit_block("There's nothing to accept: the evidence is complete. Nothing was recorded.")
        return
    reason = " ".join(str(event.get("command_args") or "").split())[:MAX_REASON]
    if not any(letter.isalnum() for letter in reason):
        hookio.emit_block("Why do you accept it? %s. Nothing was recorded." % TRY)
        return

    record = _save(root, reason, [problem.summary for problem in found], current)
    ledger.mark(path, "accepted", fingerprint=current, record=record["name"])
    where = "%s/%s.json" % (testdocs.FOLDER + "/" + testdocs.ACCEPTED, record["name"])
    extra = _rebuild(root)
    unproved = "; ".join(record["not proved"])
    hookio.emit_context(
        "UserPromptExpansion",
        "Exhibit recorded the user's decision in %s. Accepted without proof: %s. It lasts until a project file changes.%s"
        % (where, unproved, extra),
        "Exhibit: accepted and recorded in %s, which is shared through Git. It lasts until a project file changes.%s" % (where, extra))


def _save(root, reason, unproved, current):
    by, now = user_name(root), datetime.datetime.now()
    folder = testdocs.folder_of(root) / testdocs.ACCEPTED
    name = record_name(now, by, {path.stem for path in folder.glob("*.json")})
    record = {
        "name": name, "date": now.strftime("%Y-%m-%d %H:%M"), "by": by, "reason": reason, "not proved": unproved,
        "version": git_output(root, "describe", "--tags", "--always", "--dirty"), "fingerprint": current,
    }
    testdocs.write_text(folder / (name + ".json"), json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return record


def _rebuild(root):
    """Show it in the report and workbook. The decision is already safe if this fails."""
    if not (testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file():
        return ""
    try:
        testdocs.build(root)
        return ""
    except testdocs.DocsError:
        return " The workbook couldn't be updated. Run: exhibit.py docs build"


def for_current_files(root):
    """Return the newest decision about exactly the files as they are now, or None."""
    current = fingerprint(root)
    if current == UNAVAILABLE:
        return None
    try:
        found = [record for record in testdocs.load_accepted(root) if matches(record["fingerprint"], current)]
    except testdocs.DocsError:
        return None
    found = [record for record in found if _trusted(root, record)]
    return found[-1] if found else None


def _trusted(root, record):
    """A decision counts unless a ledger here shows the agent touching Exhibit's records since it was made, which could
    mean the agent wrote it. The user's own acceptance of it in that ledger, after the touch, still counts."""
    from .paths import evidence_dir
    folder = evidence_dir(root) / ".ledger"
    made = str(record.get("date") or "").replace(" ", "T")
    doubted = False
    for path in sorted(folder.glob("*.jsonl")) if folder.is_dir() else ():
        lines = ledger.read(path)
        touches = [i for i, line in enumerate(lines) if ledger.touches_records(line, root)]
        if any(line.get("event") == "accepted" and line.get("record") == record.get("name") and i > max(touches or [-1])
               for i, line in enumerate(lines)):
            return True
        if any(str(lines[i].get("ts") or "9999")[:16] >= made[:16] for i in touches):
            doubted = True
    return not doubted
