"""Run the test cases and record a test round."""
import datetime
import getpass
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import safety, unchanged
from .fingerprint import fingerprint
from .paths import evidence_dir
from .shell import execute, is_missing, tidy
from .testdocs import COLUMNS, COMMAND, PERSON, RESULTS, DocsError, build, keep_rounds, load, person, problems, save_round

TIMEOUT = 900
TEMPLATES = Path(__file__).resolve().parents[2] / "skills" / "exhibit" / "templates"


def choose(docs, only=()):
    """Return the active test cases to include."""
    active = [case for case in docs.cases if case["Status"] == "Active"]
    unknown = sorted(set(only) - {case["ID"] for case in active})
    if unknown:
        raise DocsError("Not an active test case: %s" % ", ".join(unknown))
    if not active:
        raise DocsError("There are no active test cases in test-cases.csv.")
    return [case for case in active if not only or case["ID"] in only]


def run_round(root, only=(), by=None, version=None, note="", timeout=TIMEOUT, progress=lambda line: None, again=False,
              record=True):
    """Run every chosen case, record the round and rebuild the workbook.

    With record=False, as before a push, nothing in docs/ changes: the logs and the state go to the private evidence
    folder only, so a later run can still skip what passed while nothing changed.

    Test commands run rounds.parallel at a time. One that fails is run again on its own, and that result is kept, so
    tests that get in each other's way never show as failed. A command that passed in the newest round is left out if
    nothing has changed since (see unchanged.py), unless again; if that leaves nothing, no round is recorded and the
    result says which round still holds. A round that leaves some out is a Selected round.
    """
    from .config import settings
    wanted = settings(root)[0]["rounds"]
    docs = load(root)
    broken = problems(docs)
    if broken:
        raise DocsError("Fix the test documents first:\n" + "\n".join("- " + p for p in broken))
    if record:
        build(root)  # reads people's changes first
        docs = load(root)
    cases = choose(docs, only)
    by, now = by or user_name(root), datetime.datetime.now()
    name = record_name(now, by, {item["round"] for item in docs.rounds})
    if not record:
        name += "-unrecorded"  # its logs never share a folder with a recorded round
    first = {}  # command -> the first case that runs it, which names its log
    for case in cases:
        if case["Type"] == "Automated":
            first.setdefault(case["Steps or command"], case["ID"])
    held, still = ({}, set()) if again else _still_good(root, recorded_only=record)
    skipped = {command for command in first if command in still}
    if skipped:
        cases = [case for case in cases if case["Type"] == "Automated" and case["Steps or command"] not in skipped]
        first = {command: case for command, case in first.items() if command not in skipped}
        if not cases:
            return {"round": None, "same_as": held, "results": []}
    before, state, logs = fingerprint(root), unchanged.state(root), _log_folder(root, name)
    done = _run_all(root, first, logs, timeout, wanted["parallel"])
    results = []
    for case in cases:
        item = dict.fromkeys(COLUMNS[RESULTS][1:], "")
        item.update({"Test case": case["ID"], "Recorded by": PERSON, "Result": "NOT RUN"})
        if case["Type"] == "Automated":
            item["Result"], item["Actual result"] = done[case["Steps or command"]]
            item.update({"Recorded by": COMMAND, "Tester": by, "Tested on": now.strftime("%Y-%m-%d")})
        results.append(item)
        progress("%-8s %s  %s" % (item["Result"], case["ID"], case["Test case"]))
    if fingerprint(root) != before:
        note = "; ".join(part for part in (note, "files changed while the round was running") if part)
    elif state:
        passed = {command for command in first if done[command][0] == "PASS"}  # a failure always runs again
        ran = sorted((still if skipped else set()) | passed)
        (logs / STATE).write_text(json.dumps({"state": state, "commands": ran, "round": held if skipped else name},
                                             indent=1) + "\n", encoding="utf-8")
    if skipped:
        note = "; ".join(part for part in (note, "only what %s didn't run; nothing else has changed since" % held) if part)
    result = {
        "round": name, "date": now.strftime("%Y-%m-%d %H:%M"), "by": by,
        "version": version or git_output(root, "describe", "--tags", "--always", "--dirty"),
        "fingerprint": before, "scope": "Selected" if only or skipped else "Full", "note": note, "results": results,
    }
    if record:
        save_round(docs, result)
        keep_rounds(load(root), by, wanted["keep"])
        build(root)
    return result


STATE = "state.json"  # in a round's log folder: the project's files when it ran, and the commands it covers


def _still_good(root, recorded_only=True):
    """Return (round, commands) from the newest round if nothing has changed since it ran, else (None, empty set).

    A recorded round never leans on an unrecorded run, or the workbook would miss the results.
    """
    folder = evidence_dir(root) / "rounds"
    saved = sorted(folder.glob("*/" + STATE), key=lambda path: path.stat().st_mtime) if folder.is_dir() else []
    if recorded_only:
        saved = [path for path in saved if not path.parent.name.endswith("-unrecorded")]
    if not saved:
        return None, set()
    try:
        data = json.loads(saved[-1].read_text(encoding="utf-8"))
        state, commands, held = data["state"], data["commands"], data["round"]
    except (OSError, ValueError, KeyError, TypeError):
        return None, set()
    if not (isinstance(commands, list) and unchanged.nothing_since(root, saved[-1].stat().st_mtime)
            and state == unchanged.state(root)):
        return None, set()
    return held, {command for command in commands if isinstance(command, str) and not unchanged.DATABASE.search(command)}


def _run_all(root, first, logs, timeout, parallel):
    """Run each command once, some at a time; run a failure again alone and keep that. Returns command -> result."""
    def one(command):
        return run_command(root, command, logs / (first[command] + ".log"), timeout)
    if parallel <= 1 or len(first) <= 1:
        return {command: one(command) for command in first}
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        done = dict(zip(first, pool.map(one, first)))
    for command, (result, _) in done.items():
        if result == "FAIL":
            done[command] = one(command)
    return done


def run_command(root, command, log, timeout=TIMEOUT):
    """Run one test command and save its output. Return (result, short description)."""
    refused = safety.reason(command, root)
    if refused:
        log.write_bytes(("$ %s\nNot run: it %s.\n" % (command, refused)).encode("utf-8"))
        return "NOT RUN", "not run, because it %s; checks must only read. Run it by hand if it's safe" % refused
    output, code = execute(root, command, timeout)
    outcome = "stopped after %d seconds" % timeout if code is None else "exit code %d" % code
    from . import masking
    patterns = masking.team_patterns(root)
    output = masking.mask(output, patterns)  # the result is shared through Git, and the log can be
    log.write_bytes(("$ %s\n%s\n%s\n" % (masking.mask(command, patterns), output, outcome)).encode("utf-8"))
    if is_missing(root, command, code):
        return "NOT RUN", "%s isn't installed on this computer" % command.split()[0]
    lines = [line.strip() for line in tidy(root, output).splitlines() if line.strip(" -=*_\t")]
    return ("PASS" if code == 0 else "FAIL"), " · ".join([outcome] + lines[-2:])[:300]


def user_name(root):
    """Return the Git name, or else the computer login."""
    name = git_output(root, "config", "user.name")
    if name:
        return name
    try:
        return "%s (computer login)" % getpass.getuser()
    except (ImportError, KeyError, OSError):
        return "unknown"


def git_output(root, *args):
    try:
        out = subprocess.run(
            ("git",) + args, cwd=str(root), timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.decode("utf-8", "replace").strip() if out.returncode == 0 else ""


def record_name(now, by, taken):
    """Return a name with the time and the person, which isn't in taken."""
    base = name = "%s-%s" % (now.strftime("%Y%m%d-%H%M"), person(by))
    number = 2
    while name in taken:
        name, number = "%s-%d" % (base, number), number + 1
    return name


def _log_folder(root, name):
    """Raw output can contain anything, so it goes where Git doesn't share it."""
    evidence = evidence_dir(root)
    logs = evidence / "rounds" / name
    logs.mkdir(parents=True, exist_ok=True)
    if not (evidence / ".gitignore").exists() and (TEMPLATES / "evidence.gitignore").is_file():
        shutil.copyfile(str(TEMPLATES / "evidence.gitignore"), str(evidence / ".gitignore"))
    return logs
