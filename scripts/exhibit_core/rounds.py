"""Run the test cases and record a test round."""
import datetime
import getpass
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

from . import safety
from .fingerprint import fingerprint
from .paths import evidence_dir
from .shell import execute, is_missing, tidy
from .testdocs import COLUMNS, COMMAND, PERSON, RESULTS, DocsError, build, load, problems, save_round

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


def run_round(root, only=(), by=None, version=None, note="", timeout=TIMEOUT, progress=lambda line: None):
    """Run every chosen case, record the round and rebuild the workbook."""
    docs = load(root)
    broken = problems(docs)
    if broken:
        raise DocsError("Fix the test documents first:\n" + "\n".join("- " + p for p in broken))
    build(root)  # reads people's changes first
    docs = load(root)
    cases = choose(docs, only)
    by, now = by or user_name(root), datetime.datetime.now()
    name = record_name(now, by, {record["round"] for record in docs.rounds})
    before, logs = fingerprint(root), _log_folder(root, name)
    done, results = {}, []
    for case in cases:
        item = dict.fromkeys(COLUMNS[RESULTS][1:], "")
        item.update({"Test case": case["ID"], "Recorded by": PERSON, "Result": "NOT RUN"})
        if case["Type"] == "Automated":
            command = case["Steps or command"]
            if command not in done:
                done[command] = run_command(root, command, logs / (case["ID"] + ".log"), timeout)
            item["Result"], item["Actual result"] = done[command]
            item.update({"Recorded by": COMMAND, "Tester": by, "Tested on": now.strftime("%Y-%m-%d")})
        results.append(item)
        progress("%-8s %s  %s" % (item["Result"], case["ID"], case["Test case"]))
    if fingerprint(root) != before:
        note = "; ".join(part for part in (note, "files changed while the round was running") if part)
    record = {
        "round": name, "date": now.strftime("%Y-%m-%d %H:%M"), "by": by,
        "version": version or git_output(root, "describe", "--tags", "--always", "--dirty"),
        "fingerprint": before, "scope": "Selected" if only else "Full", "note": note, "results": results,
    }
    save_round(docs, record)
    build(root)
    return record


def run_command(root, command, log, timeout=TIMEOUT):
    """Run one test command and save its output. Return (result, short description)."""
    refused = safety.reason(command, root)
    if refused:
        log.write_bytes(("$ %s\nNot run: it %s.\n" % (command, refused)).encode("utf-8"))
        return "NOT RUN", "not run, because it %s; checks must only read. Run it by hand if it's safe" % refused
    output, code = execute(root, command, timeout)
    outcome = "stopped after %d seconds" % timeout if code is None else "exit code %d" % code
    log.write_bytes(("$ %s\n%s\n%s\n" % (command, output, outcome)).encode("utf-8"))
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
    plain = unicodedata.normalize("NFKD", by.split(" (")[0]).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub("[^a-z0-9]+", "-", plain).strip("-") or "unknown"
    base = name = "%s-%s" % (now.strftime("%Y%m%d-%H%M"), slug)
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
