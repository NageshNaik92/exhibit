"""The stop gate: the agent can't finish with a claim that isn't proved.

It only acts when the agent changed project files and its last message claims
that the work is finished. Then the first problem it finds goes back to the
agent. If anything goes wrong in here, the agent is let go.
"""
import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import fingerprint as prints
from . import hookio, ledger, limits, tasks
from .claims import is_claim
from .config import DEFAULTS, NAMES, settings
from .evidence import _is_proof_file, _proof_paths, parse_criteria, parse_evidence, validate_task
from .paths import evidence_dir, task_dirs

ACCEPT = "To accept the work as it is, type /exhibit:accept and why."

# Saving work and installing packages aren't work that needs proof.
ROUTINE = re.compile(r"\b(?:git\s|(?:npm|pnpm|yarn|bun)\s+(?:install|ci)\b|pip3?\s+(?:un)?install\b)[^;&|\n]*")
TOOLS = {"dbt", "pytest", "npm", "npx", "pnpm", "yarn", "python", "playwright", "make", "go", "cargo", "mvn", "gradle", "node",
         "dotnet",
         # databases
         "snow", "snowsql", "duckdb", "psql", "bq", "sqlite3", "sqlcmd", "mysql", "mariadb", "sqlplus", "dbsqlcli"}
PYTHON = re.compile(r"(?<![\w.-])(?:python[\d.]*|py)(?:\.exe)?[\"']?(?:\s+-[23][\d.]*)?(?=\s)", re.I)
SAME_TIME = 2  # seconds. Hooks run in the background, so lines this close can be in the wrong order.


@dataclass
class Found:
    code: str
    message: str  # what the agent is told
    summary: str  # what is recorded if the user accepts it


def stop(event, root, mode=None, most=None):
    """The Stop hook. mode "warn" only tells the user. Unless given, both come from exhibit.yml."""
    out = _Output()
    try:
        if mode is None or most is None:
            path = ledger.ledger_path(root, event.get("session_id"))
            values, problem = settings(root)
            mode, most = mode or values["gate"]["mode"], most or values["gate"]["max_blocks_per_request"]
            if problem:
                out.config_note(path, "Exhibit couldn't use %s, so it used its default settings." % problem)
            elif (mode, most) != _strictest(mode, most) and _agent_changed_settings(ledger.read(path)):
                mode, most = _strictest(mode, most)
                out.config_note(path, "The agent changed Exhibit's settings in this session, so the stop gate kept its "
                                      "default rules. They apply again in a new session.")
        _stop(event, root, mode, most, out)
        out.finish()
    except Exception as error:  # never keep the agent going because of a fault in here
        if not out.sent:
            hookio.emit_allow("Exhibit couldn't check this answer, so it let it through (%s: %s)."
                              % (type(error).__name__, str(error)[:200]))


def _strictest(mode, most):
    """The gate's settings, made no looser than the defaults."""
    default = DEFAULTS["gate"]
    return default["mode"], min(most, default["max_blocks_per_request"])


def _agent_changed_settings(lines):
    """Return True if the agent edited exhibit.yml in this session, so it can't loosen its own gate."""
    for line in lines:
        path, command = line.get("file_path"), line.get("command")
        if isinstance(path, str) and Path(path).name in NAMES:
            return True
        if isinstance(command, str) and line.get("changes_files") and any(name in command for name in NAMES):
            return True
    return False


class _Output:
    """Sends at most one answer, and adds a note about a bad exhibit.yml once per session."""

    def __init__(self):
        self.note, self.sent = None, False

    def config_note(self, ledger_file, note):
        memory = ledger_file.with_suffix(".config-note")
        try:
            if memory.read_text(encoding="utf-8") == note:
                return  # already told
        except OSError:
            pass
        self.note, self.memory = note, memory

    def allow(self, note=None):
        hookio.emit_allow(self._with_note(note))
        self.sent = True

    def block(self, reason, note=None):
        hookio.emit_block(reason, self._with_note(note))
        self.sent = True

    def finish(self):
        if not self.sent and self.note:
            self.allow()

    def _with_note(self, note):
        if not self.note:
            return note
        try:
            self.memory.parent.mkdir(parents=True, exist_ok=True)
            self.memory.write_text(self.note, encoding="utf-8")
        except OSError:
            pass
        return " ".join(part for part in (self.note, note) if part)


def _stop(event, root, mode, most, out):
    path = ledger.ledger_path(root, event.get("session_id"))
    lines = ledger.read(path)
    if not is_claim(event.get("last_assistant_message")) or not work(lines, root):
        return
    current = prints.fingerprint(root)
    if unchanged(lines, current) or is_accepted(lines, root, current):
        return
    memory = path.with_suffix(".gate.json")
    state = _read_state(memory)
    found = problems(root, lines, current)
    if not found:
        note = _left_to_check(root, lines, current)
        if note and state.get("noted") != current:
            out.allow(note)
        _write_state(memory, {"noted": current})
        return
    if current != prints.UNAVAILABLE and state.get("released") == current:
        return  # the user already knows about this
    if limits.is_over(lines, event.get("prompt_id")):
        _write_state(memory, {"released": current})
        out.allow("Exhibit: the agent reached the team's limit, and this isn't proved. %s %s" % (_sentence(found[0].summary), ACCEPT))
        return
    request = event.get("prompt_id")
    blocks = state.get("blocks", 0) if state.get("request") == request else 0
    state = {"request": request, "blocks": blocks, "reason": found[0].code}
    if mode == "warn" or blocks >= most:
        _write_state(memory, dict(state, released=current))
        start = "Exhibit: this isn't proved." if mode == "warn" else "Exhibit stopped blocking after %d attempts." % blocks
        out.allow("%s %s %s" % (start, _sentence(found[0].summary), ACCEPT))
        return
    _write_state(memory, dict(state, blocks=blocks + 1))
    note = "Exhibit asked the agent to prove its work. %s %s" % (_sentence(found[0].summary), ACCEPT)
    out.block("Exhibit: " + found[0].message, None if blocks else note)  # telling the user once is enough


# --- What happened in this session ----------------------------------------

def work(lines, root):
    """Return the ledger lines that changed the project in a way that needs proof."""
    return [line for line in lines if _is_edit(line) or _is_changing_command(line, root)]


def _is_edit(line):
    path = line.get("file_path")
    return bool(isinstance(path, str) and line.get("changes_files") and not path.startswith(prints.IGNORED))


def _is_changing_command(line, root):
    command = line.get("command")
    return bool(isinstance(command, str) and line.get("changes_files")
                and ledger.changes_files(ROUTINE.sub("", ledger.unquoted(command)), root))


def unchanged(lines, current):
    """Return True if only commands ran, and the files are still what they were at the start."""
    return (not any(_is_edit(line) for line in lines) and current != prints.UNAVAILABLE
            and any(line.get("event") == "start" and line.get("fingerprint") == current for line in lines))


def is_accepted(lines, root, current):
    """Return True if the user accepted the files exactly as they are now.

    Only Exhibit writes an acceptance, when the user types /exhibit:accept. One from before the agent last touched
    Exhibit's records could be the agent's own, so it doesn't count.
    """
    touched = max([i for i, line in enumerate(lines) if ledger.touches_records(line, root)] or [-1])
    marks = [i for i, line in enumerate(lines) if line.get("event") == "accepted" and i > touched]
    if not marks:
        return False
    if current == prints.UNAVAILABLE:
        return not work(lines[marks[-1]:], root)
    return any(lines[i].get("fingerprint") == current for i in marks)


# --- What isn't proved ----------------------------------------------------

def problems(root, lines, current):
    """Return everything that keeps the work from being proved, the most basic first."""
    task, found = _evidence(root, lines, current)
    return found + _document_problems(root)


def _evidence(root, lines, current):
    """Return (task folder, problems) for the evidence that fits this session best."""
    folders = task_dirs(evidence_dir(root))
    start = min([_time(line) for line in work(lines, root)] or [0])
    recent = [f for f in folders if (f / "EVIDENCE.md").is_file() and (f / "EVIDENCE.md").stat().st_mtime + SAME_TIME >= start]
    first = None
    for folder in recent[:5]:  # another session may be working here too
        found = _task_problems(root, folder, lines, current)
        if not found:
            return folder, []
        first = first or (folder, found)
    if first is None or first[0] != folders[0]:
        return None, [Found("NO_EVIDENCE", "no evidence for this task. Follow the exhibit skill: write .evidence/<task>/EVIDENCE.md "
                            "before claiming done.", "There is no evidence for this task")]
    return first


def _task_problems(root, task, lines, current):
    evidence = parse_evidence(task / "EVIDENCE.md")
    found = [_found(p.code, p.message) for p in validate_task(task)]
    if current != prints.UNAVAILABLE:
        if evidence.fingerprint in (None, prints.UNAVAILABLE):
            found.append(_found("NO_FINGERPRINT", "EVIDENCE.md has no fingerprint. Run exhibit.py fingerprint after the last check "
                                                  "and write down what it prints."))
        elif not prints.matches(evidence.fingerprint, current):
            found.append(_found("STALE_FINGERPRINT", "files changed after the evidence was captured. Re-run the checks and "
                                                     "update EVIDENCE.md."))
    found += _criteria_changed(task, lines)
    found += _commands_not_run(root, evidence, lines, task)
    found += _not_small(root, task, lines)
    found += _old_proof(task, evidence, lines)
    if evidence.verdict in ("NOT DONE", "BLOCKED"):
        rows = ", ".join("#%d %s" % (row.num, row.criterion) for row in evidence.rows if row.result == "FAIL")
        found.append(Found("CLAIM_CONTRADICTS_VERDICT",
                           "your message says done, but the verdict is %s. Report the real status." % evidence.verdict,
                           "The verdict is %s%s" % (evidence.verdict, ". Failed: " + rows if rows else "")))
    return found


def _criteria_changed(task, lines):
    """Criteria are frozen at the first change to the project. A later change needs its own Changed: line."""
    frozen = next((line for line in lines if line.get("event") == "criteria" and line.get("task") == task.name), None)
    if frozen is None or not isinstance(frozen.get("items"), dict) or not (task / "CRITERIA.md").is_file():
        return []
    now = parse_criteria(task / "CRITERIA.md")
    if len(now.changed) > int(frozen.get("changed") or 0):
        return []
    before = {str(k): " ".join(str(v).split()) for k, v in frozen["items"].items()}
    after = {str(n): " ".join(now.items[n].split()) for n in now.numbers}
    differ = sorted({n for n in set(before) | set(after) if before.get(n) != after.get(n)}, key=int)
    if not differ:
        return []
    return [_found("CRITERIA_CHANGED", "criterion #%s changed after the work began, with no new Changed: line. Put it back, or "
                                       "add a line `Changed: #%s <what changed and why>` to CRITERIA.md." % (differ[0], differ[0]))]


def _commands_not_run(root, evidence, lines, task=None):
    """Compare the commands that the evidence cites with what the ledger says ran since the last edit."""
    edits = [_time(line) for line in lines if _is_edit(line)]
    since = max(edits) - SAME_TIME if edits else 0
    ran = [line["command"] for line in lines if isinstance(line.get("command"), str) and _time(line) >= since]
    if any(len(command) >= ledger.MAX_COMMAND for command in ran):
        return []  # the ledger doesn't have the whole command
    if any(re.search(r"exhibit\.py\W+docs\s+(?:round|sync)\b", command) for command in ran):
        ran += _round_commands(root)
    if task is not None and any(re.search(r"exhibit\.py\W+verify\b", command) for command in ran):
        # It runs what CRITERIA.md names, so those commands aren't in the ledger. Only results saved since count.
        ran += [command for log, command, _, _, _ in tasks.saved_checks(task) if (task / "logs" / log).stat().st_mtime >= since]
    ran = [PYTHON.sub("python", command) for command in ran]
    found = []
    for row in evidence.rows:
        for cited in re.findall(r"`([^`]+)`", row.check) if row.result != "UNVERIFIED" else ():
            words = _command_words(cited)
            pattern = r"(?<![\w-])" + r"\b[^;&|\n]*\s[\"']?".join(re.escape(w) for w in words) + r"(?![\w-])"
            if words and not any(re.search(pattern, command) for command in ran):
                found.append(_found("UNRUN_COMMAND", 'row #%d cites "%s", but no such command ran after the last edit. Run it and '
                                                     "record the result." % (row.num, cited)))
                break
    return found


def _not_small(root, task, lines):
    """A task started as small must have stayed small."""
    why = tasks.why_not_small(root, task, {line["file_path"] for line in lines if _is_edit(line)})
    return [_found("NOT_SMALL", "CRITERIA.md says this is a small change, but %s. Take out the Size: line, add the criteria "
                                "and checks that the full method asks for, then verify again." % why)] if why else []


def _old_proof(task, evidence, lines):
    """A row whose proof files were all saved before the last edit doesn't prove the code as it is now.

    Baselines (files starting 00-) are meant to be from before, so they don't count either way.
    """
    edits = [_time(line) for line in lines if _is_edit(line)]
    if not edits:
        return []
    last = max(edits) - SAME_TIME
    for row in evidence.rows:
        if row.result == "UNVERIFIED":
            continue
        files = [task / p for p in _proof_paths(row.proof) if _is_proof_file(task, p) and not Path(p).name.startswith("00-")]
        if files and all(f.stat().st_mtime < last for f in files):
            return [_found("OLD_PROOF", "row #%d's proof was saved before the last edit, so it doesn't show the code as it "
                                        "is now. Run the check again and save its output." % row.num)]
    return []


def _command_words(cited):
    """Return the first two words of a command that's certain to be one, or nothing."""
    for part in re.split(r"&&|\|\||[;|\n]", PYTHON.sub("python", cited + " ")):
        words = part.split()
        if words and _tool(words[0]) in TOOLS:
            return [_tool(words[0])] + words[1:2]
    return []


def _tool(word):
    """dbt, "C:/venv/Scripts/dbt.exe" and /usr/bin/dbt are all dbt."""
    name = re.split(r"[\\/]", word.strip("\"'"))[-1].lower()
    return re.sub(r"\.(exe|cmd|bat)$", "", name)


def _round_commands(root):
    """A test round runs these itself, so they aren't in the ledger."""
    from . import testdocs
    try:
        docs = testdocs.load(root)
    except testdocs.DocsError:
        return []
    ran = {item["Test case"] for record in docs.rounds[-1:] for item in record["results"] if item["Result"] in ("PASS", "FAIL")}
    return [case["Steps or command"] for case in docs.cases if case["ID"] in ran]


def _document_problems(root):
    from . import config, projectdocs, testdocs
    if not config.documents_on(root) or not (testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file():
        return []  # this project doesn't use them
    try:
        found = testdocs.check(root)[0] + projectdocs.check(root)[0]
    except testdocs.DocsError as error:
        found = [str(error)]
    if not found:
        return []
    more = " (and %d more)" % (len(found) - 1) if len(found) > 1 else ""
    return [Found("STALE_DOCS", "the project documents need attention: %s%s Fix it, run exhibit.py docs build, then "
                  "exhibit.py docs check." % (_sentence(found[0]), more), "The project documents need attention: " + found[0])]


def _left_to_check(root, lines, current):
    """Return a note about the rows that nobody has verified yet."""
    task, _ = _evidence(root, lines, current)
    rows = [row for row in parse_evidence(task / "EVIDENCE.md").rows if row.result == "UNVERIFIED"]
    if rows:
        return "Exhibit: need to check separately: %s." % "; ".join("#%d %s" % (row.num, row.criterion) for row in rows)
    return None


# --- Small helpers --------------------------------------------------------

def _found(code, message):
    """The first sentence says what's wrong. The rest tells the agent what to do."""
    summary = re.split(r"(?<=[^.])\.(?:\s|$)", message)[0]
    return Found(code, message, summary[:1].upper() + summary[1:])


def _sentence(text):
    return text if text.endswith((".", "!", "?")) else text + "."


def _time(line):
    try:
        return datetime.datetime.fromisoformat(line["ts"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return 0


def _read_state(path):
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def _write_state(path, state):
    path.write_text(json.dumps(state) + "\n", encoding="utf-8")
