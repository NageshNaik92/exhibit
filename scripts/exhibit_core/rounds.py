"""Run the test cases and record a test round."""
import datetime
import getpass
import os
import re
import shutil
import signal
import subprocess
import sys
import unicodedata
from pathlib import Path

from .fingerprint import fingerprint
from .paths import evidence_dir
from .testdocs import COLUMNS, COMMAND, PERSON, RESULTS, DocsError, build, load, problems, save_round

TIMEOUT = 900
SHELL_WORDS = {"cd", "echo", "set", "test", "[", "export", "if", "for", "call", "source", ".", "exit", "type"}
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
    name = _round_name(docs, now, by)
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
        "version": version or _git(root, "describe", "--tags", "--always", "--dirty"),
        "fingerprint": before, "scope": "Selected" if only else "Full", "note": note, "results": results,
    }
    save_round(docs, record)
    build(root)
    return record


def run_command(root, command, log, timeout=TIMEOUT):
    """Run one command from the repo root. Return (result, short description)."""
    # "python" may be missing, or only a placeholder on Windows, so use this Python.
    actual = re.sub(r"^python3?(?=\s)", lambda _: '"%s"' % sys.executable, command)
    with log.open("wb") as file:
        process = subprocess.Popen(
            actual, shell=True, cwd=str(root), start_new_session=os.name != "nt",
            stdin=subprocess.DEVNULL, stdout=file, stderr=subprocess.STDOUT,
        )
        try:
            code = process.wait(timeout)
            outcome = "exit code %d" % code
        except BaseException as error:
            _stop(process)
            if not isinstance(error, subprocess.TimeoutExpired):
                raise
            code, outcome = None, "stopped after %d seconds" % timeout
    output = log.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
    log.write_bytes(("$ %s\n%s\n%s\n" % (command, output, outcome)).encode("utf-8"))
    if code in (1, 127, 9009) and _is_missing(root, actual):
        return "NOT RUN", "%s isn't installed on this computer" % command.split()[0]
    lines = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", output).splitlines()
    lines = [line.strip() for line in lines if line.strip(" -=*_\t")]
    text = " · ".join([outcome] + lines[-2:])
    for path, short in ((str(root), "."), (str(Path.home()), "~")):  # this text is shared through Git
        text = text.replace(path, short).replace(path.replace("\\", "/"), short)
    return ("PASS" if code == 0 else "FAIL"), text[:300]


def _stop(process):
    """Stop the command and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def _is_missing(root, command):
    match = re.match(r'"([^"]+)"|(\S+)', command)
    program = match.group(1) or match.group(2)
    if program in SHELL_WORDS:
        return False
    if "/" in program or "\\" in program:
        return not (Path(root) / program).exists()
    return shutil.which(program) is None


def user_name(root):
    """Return the Git name, or else the computer login."""
    name = _git(root, "config", "user.name")
    if name:
        return name
    try:
        return "%s (computer login)" % getpass.getuser()
    except (ImportError, KeyError, OSError):
        return "unknown"


def _git(root, *args):
    try:
        out = subprocess.run(
            ("git",) + args, cwd=str(root), timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.decode("utf-8", "replace").strip() if out.returncode == 0 else ""


def _round_name(docs, now, by):
    plain = unicodedata.normalize("NFKD", by.split(" (")[0]).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub("[^a-z0-9]+", "-", plain).strip("-") or "unknown"
    base = name = "%s-%s" % (now.strftime("%Y%m%d-%H%M"), slug)
    taken, number = {record["round"] for record in docs.rounds}, 2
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
