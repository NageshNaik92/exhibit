"""Git's pre-commit and pre-push hooks: a quick check before each commit, every test case before each push.

They're installed only when the user asks (`exhibit.py hooks install`, offered by /exhibit:init), into the folder Git
uses for hooks, and never over a hook that isn't Exhibit's. Exact facts only: the commit check passes when the evidence
matches the files, or when no ledger shows the agent changing anything after its latest evidence, so a person's own
commits are never stopped. Neither hook changes anything in docs/.
"""
import datetime
import sys
from pathlib import Path

from . import gate, ledger
from .config import documents_on, settings
from .evidence import parse_evidence, validate_task
from .fingerprint import UNAVAILABLE, fingerprint, matches
from .paths import evidence_dir, task_dirs

NAMES = ("pre-commit", "pre-push")
COMMANDS = {"pre-commit": "precommit", "pre-push": "prepush"}
MARKER = "# Exhibit's hook: exhibit.py hooks remove takes it out."
SKIP = "To skip this once, add --no-verify to the git command."


# --- Before a commit ------------------------------------------------------------------------------------------------

def precommit(root):
    """Return (lines, exit code). 1 only for agent work that the evidence doesn't cover."""
    root = Path(root)
    warn = settings(root)[0]["gate"]["mode"] == "warn"
    current = fingerprint(root)
    folders = [folder for folder in task_dirs(evidence_dir(root)) if (folder / "EVIDENCE.md").is_file()]
    if current != UNAVAILABLE:
        for task in folders[:5]:  # another session may have written newer evidence
            evidence = parse_evidence(task / "EVIDENCE.md")
            if not matches(evidence.fingerprint, current):
                continue
            problems = validate_task(task)
            if problems:
                return _stop(["Exhibit: the evidence for these files, in %s, has a problem: %s: %s"
                              % (task.name, problems[0].code, problems[0].message)], warn)
            if evidence.verdict in ("NOT DONE", "BLOCKED"):
                return _stop(["Exhibit: the evidence for these files, in %s, says %s." % (task.name, evidence.verdict)], warn)
            return ["Exhibit: these files match the evidence in %s (%s)." % (task.name, evidence.verdict)], 0
        from .accepted import for_current_files
        decision = for_current_files(root)
        if decision:
            return ["Exhibit: %s accepted these files without full proof on %s." % (decision["by"], decision["date"])], 0
    since = (folders[0] / "EVIDENCE.md").stat().st_mtime if folders else None
    changed = agent_changes(root, since)
    if not changed:
        return [], 0  # only a person changed files, or no agent worked here: nothing to say
    more = " and %d more" % (len(changed) - 1) if len(changed) > 1 else ""
    after = "after its latest evidence, in %s" % folders[0].name if folders else "and there's no evidence"
    return _stop(["Exhibit: the agent changed %s%s %s. Ask it to verify the work (exhibit.py verify), or accept it with "
                  "/exhibit:accept and why." % (changed[0], more, after), SKIP], warn)


def agent_changes(root, since=None):
    """What the agent changed in the project after since (a Unix time), from every session's ledger: files it edited
    first, then commands that changed files."""
    found = []
    folder = evidence_dir(root) / ".ledger"
    for path in sorted(folder.glob("*.jsonl")) if folder.is_dir() else ():
        try:
            if since is not None and path.stat().st_mtime < since - gate.SAME_TIME:
                continue
        except OSError:
            continue
        for line in gate.work(ledger.read(path), root):
            if since is None or _time(line) >= since - gate.SAME_TIME:
                what = line.get("file_path") or "files (%s)" % str(line.get("command"))[:80]
                if what not in found:
                    found.append(what)
    return sorted(found, key=lambda what: what.startswith("files ("))


def _stop(lines, warn):
    if warn:
        return lines + ["gate.mode is warn in exhibit.yml, so this only warns."], 0
    return lines, 1


def _time(line):
    try:
        return datetime.datetime.fromisoformat(line["ts"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return float("inf")  # can't tell when, so it counts


# --- Before a push --------------------------------------------------------------------------------------------------

def prepush(root, timeout=900):
    """Run every automated test case without recording a round, or else the newest task's checks. Returns (lines, code)."""
    from . import rounds, tasks, testdocs
    root = Path(root)
    warn = settings(root)[0]["gate"]["mode"] == "warn"
    try:
        cases = testdocs.load(root).cases if (documents_on(root) and (
            testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file()) else []
    except testdocs.DocsError as error:
        return _stop(["Exhibit: the test documents can't be read, so nothing ran: %s" % error], warn)
    if any(case["Type"] == "Automated" and case["Status"] == "Active" for case in cases):
        try:
            result = rounds.run_round(root, timeout=timeout, record=False)
        except testdocs.DocsError as error:
            return _stop(["Exhibit: %s" % error], warn)
        if result["round"] is None:
            return ["Exhibit: nothing has changed since every test case last passed (%s), so nothing ran." % result["same_as"]], 0
        passed, failed, _ = testdocs.round_counts(result)
        lines = ["%-8s %s  %s" % (item["Result"], item["Test case"], item["Actual result"]) for item in result["results"]
                 if item["Result"] == "FAIL"]
        lines.append("Exhibit ran every automated test case: %d passed, %d failed. Logs: %s/rounds/%s/"
                     % (passed, failed, evidence_dir(root).name, result["round"]))
        return (_stop(lines + [SKIP], warn) if failed else (lines, 0))
    try:
        text, same = tasks.recheck(root, run=True, timeout=timeout)
    except tasks.TaskError:
        return ["Exhibit: there are no test cases or saved checks to run."], 0
    lines = ["Exhibit has no test cases here, so it ran the newest task's checks again.", text]
    return (lines, 0) if same else _stop(lines + [SKIP], warn)


# --- Installing -----------------------------------------------------------------------------------------------------

def hooks_folder(root):
    """The folder Git runs hooks from, which core.hooksPath can move."""
    from .fingerprint import GitError, _git_output
    try:
        folder = _git_output(Path(root), "rev-parse", "--git-path", "hooks").decode("utf-8", "replace").strip()
    except GitError:
        return None
    return (Path(root) / folder).resolve() if folder else None


def install(root, names=NAMES, python=None, script=None):
    """Write Exhibit's hooks. A hook that isn't Exhibit's is left as it is. Returns lines saying what was done."""
    folder = hooks_folder(root)
    if folder is None:
        return ["Exhibit couldn't find Git's hooks folder, so no hook was installed. Is this a Git repo?"]
    python = Path(python or sys.executable).as_posix()
    script = Path(script or Path(__file__).resolve().parent.parent / "exhibit.py").as_posix()
    if "'" in python + script:
        return ["Exhibit couldn't write the hooks: the path to Python or to exhibit.py has a ' in it."]
    folder.mkdir(parents=True, exist_ok=True)
    done = []
    for name in names:
        path = folder / name
        if path.exists() and MARKER not in _read(path):
            done.append("Left %s as it is: it isn't Exhibit's. To add Exhibit's check, add this line to it: \"%s\" \"%s\" %s"
                        % (path.as_posix(), python, script, COMMANDS[name]))
            continue
        path.write_bytes(_hook(name, python, script).encode("utf-8"))  # LF as written: sh needs it; works on 3.8
        path.chmod(0o755)
        done.append("Installed %s: %s." % (name, "a quick check that the agent's work has evidence" if name == "pre-commit"
                                            else "runs every automated test case, or the newest task's checks"))
    return done


def remove(root, names=NAMES):
    folder = hooks_folder(root)
    done = []
    for name in names:
        path = folder / name if folder else None
        if path is not None and path.is_file() and MARKER in _read(path):
            path.unlink()
            done.append("Removed %s." % name)
    return done or ["There were no Exhibit hooks to remove."]


def _hook(name, python, script):
    return """#!/bin/sh
%s
# Before each %s, it runs: exhibit.py %s
PY='%s'
EXHIBIT='%s'
if [ ! -f "$EXHIBIT" ] || [ ! -f "$PY" ]; then
  echo "Exhibit's %s hook couldn't find Python or exhibit.py, so it checked nothing. Run /exhibit:init again to update it." >&2
  exit 0
fi
exec "$PY" "$EXHIBIT" %s
""" % (MARKER, name.split("-")[1], COMMANDS[name], python, script, name, COMMANDS[name])


def _read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
