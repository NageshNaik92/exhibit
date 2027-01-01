"""Start and finish a task, and run a check, in one command each.

Each of these saves the agent several turns: finding the time and the user's name, reading templates and the
settings, saving output with its exit code, and fingerprinting the files. Fewer turns cost fewer tokens.
"""
import datetime
import json
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path

from . import config, masking, results, safety, unchanged
from .evidence import parse_criteria, parse_evidence, expected_verdict
from .fingerprint import UNAVAILABLE, fingerprint
from .paths import evidence_dir, latest_task
from .rounds import TEMPLATES, record_name, user_name
from .shell import execute, tidy

SHOWN_LINES = 40  # of a check's output; the rest is in the saved file
# Lines a check that passed prints only to show progress. The saved file keeps them.
PROGRESS = re.compile(r"\d\d:\d\d:\d\d\s"  # dbt's timed lines
                      r"|Previewing (inline )?node"
                      r"|(?:\S+\.py\s+)?[sxX]*\.[.sxX]*\s*(?:\[\s*\d+%\])?$"  # pytest and unittest dots
                      r"|(?:\S+\.py\s+)?[.sxX]+\s+\[\s*\d+%\]$")
BUILT_FILE = re.compile(r"\s*(?:asset\s+)?\S+\.[A-Za-z0-9]+\s+[\d.,]+\s*[kKMG]i?B\b")  # vite, rollup, webpack
LISTING = 6  # a run of this many built files is left out; a shorter one may be what a criterion reads


class TaskError(Exception):
    pass


# --- Start ------------------------------------------------------------------

SMALL_FILES = 3
NOT_CODE = {".sql": "data", ".ipynb": "data", ".csv": "data", ".parquet": "data", ".tsx": "UI", ".jsx": "UI", ".vue": "UI",
            ".svelte": "UI", ".html": "UI", ".css": "UI", ".scss": "UI", ".sass": "UI", ".less": "UI"}
LARGE = 20 * 1024
DATA_FILES = {".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".parquet", ".xml", ".sql.gz", ".xlsx"}


def why_not_small(root, task, edited):
    """Return why a task marked `Size: small` isn't small, or None. Tests and Exhibit's documents don't count."""
    try:
        head = (Path(task) / "CRITERIA.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if not re.search(r"^Size:\s*small\b", head, re.M | re.I):
        return None
    files = sorted(f for f in edited if not f.startswith("docs/"))
    for name in files:
        kind = NOT_CODE.get(Path(name).suffix.lower())
        if kind is None and (Path(root) / "dbt_project.yml").is_file() and Path(name).suffix.lower() in (".yml", ".yaml"):
            kind = "data"
        if kind:
            return "%s is a %s file" % (name, kind)
    code = [f for f in files if not re.search(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_|[._](test|spec)\.", f, re.I)]
    return "it changed %d files, and small means at most %d" % (len(code), SMALL_FILES) if len(code) > SMALL_FILES else None


def _project_files(root):
    from .fingerprint import GitError, _git_output, _split
    try:
        return [os.fsdecode(n) for n in _split(_git_output(Path(root), "ls-files", "-co", "--exclude-standard", "-z"))]
    except GitError:
        return []


def data_checks(root):
    """The two data checks that agents miss most, for a project with SQL. Agents see this even when they skip the guide."""
    if not any(name.lower().endswith(".sql") and not name.startswith((".evidence/", "docs/")) for name in _project_files(root)):
        return []
    return ["If this changes data, also add these criteria, checked against the raw source and not with the model's own logic:",
            "- The new or changed column's total equals the source's total, with no join or filter. Tell the user about any rows or "
            "money left out.",
            "- Every source value that's cast or joined is usable: count the ones that aren't plain numbers, dates or known keys."]


def large_data_files(root):
    """Name the project's large data files, so the agent queries them instead of reading them."""
    found = []
    for name in _project_files(root):
        if Path(name).suffix.lower() in DATA_FILES and not name.startswith((".evidence/", "docs/")) and not name.endswith("-lock.json"):
            try:
                size = (Path(root) / name).stat().st_size
            except OSError:
                continue
            if size >= LARGE:
                found.append((size, name))
    if not found:
        return []
    found.sort(reverse=True)
    more = " and %d more" % (len(found) - 8) if len(found) > 8 else ""
    return ["Large data files. Don't open them: query them, or read the first 5 lines: %s%s." % (
        ", ".join("%s (%d KB)" % (name, size // 1024) for size, name in found[:8]), more)]


def start(root, title, by=None, now=None, small=False):
    """Create the task folder and return what the agent needs to write CRITERIA.md."""
    root, now = Path(root), now or datetime.datetime.now().astimezone()
    by = by or user_name(root)
    evidence = evidence_dir(root)
    taken = {p.name for p in evidence.iterdir()} if evidence.is_dir() else set()
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "task"
    base = record_name(now, by, set())
    name = folder = "%s-%s" % (base, slug) if not base.endswith("-unknown") else "%s-%s" % (base[:-8], slug)
    number = 2
    while name in taken:
        name, number = "%s-%d" % (folder, number), number + 1
    task = evidence / name
    for part in ("logs", "q"):
        (task / part).mkdir(parents=True, exist_ok=True)
    made = []
    if not (evidence / ".gitignore").exists() and (TEMPLATES / "evidence.gitignore").is_file():
        shutil.copyfile(str(TEMPLATES / "evidence.gitignore"), str(evidence / ".gitignore"))
        made.append("%s/.gitignore" % evidence.name)
    if not small:
        made += _documents(root)
    lines = [
        "Task folder: %s/" % task.relative_to(root).as_posix(),
        "By: %s" % by,
    ]
    if made:
        lines.append("Set up: %s" % ", ".join(made))
    lines += compiled_note(root)
    from .lineage import downstream_note
    below = large_data_files(root) + downstream_note(root, title)
    if small:
        if data_checks(root):
            below.append("If this changes data, it isn't small: start again without --small.")
        return task, "\n".join(lines + [""] + team_rules(root) + (below and [""] + below) + [
            "", "Before your first edit, write %s/CRITERIA.md with one to three criteria:" % task.relative_to(root).as_posix(), "",
            "# Criteria — %s" % title, "Created: %s" % now.isoformat(timespec="seconds"), "By: %s" % by, "Size: small",
            "Request: <the user's request in one line>", "",
            "1. <what must be true>", "   test: <a command that fails when it isn't>",
            "2. The tests that cover the change still pass",
            "   test: <only the tests for the files you change; verify --full runs the whole suite>", "",
            "Baselines: n/a (no data change)", "", "After your last edit: exhibit.py verify"])
    below += data_checks(root)
    lines += [""] + team_rules(root) + ([""] + below if below else []) + ["", "Before your first edit, write %s/CRITERIA.md:" % task.relative_to(root).as_posix(), "",
                                         "# Criteria — %s" % title,
                                         "Created: %s" % now.isoformat(timespec="seconds"),
                                         "By: %s" % by,
                                         "Request: <the user's request in one line>",
                                         "",
                                         "1. [keep] <a criterion that should always stay true>",
                                         "   test: <a command that fails when it's false>",
                                         "2. <a criterion whose result you have to read>",
                                         "   check [baseline]: <a command that shows it; [baseline] also runs it before the edit>",
                                         "",
                                         "Baselines: <exhibit.py baseline, or why there is none>",
                                         "",
                                         "Then: exhibit.py baseline (if any are marked), the change, exhibit.py verify."]
    return task, "\n".join(lines)


COMPILED = ("*.pyc", "*.pyo", "*.class")


def compiled_note(root):
    """Warn when git tracks compiled files: running the code rewrites them, so no check is ever given again."""
    from .fingerprint import GitError, _git
    try:
        found = _git(root, "ls-files", "-z", "--", *COMPILED)
    except GitError:
        return []
    names = [name for name in found.stdout.decode("utf-8", "replace").split("\0") if name] if found.returncode == 0 else []
    if not names:
        return []
    return ["Note: git tracks %d compiled file%s, such as %s. Running the code can rewrite them, so checks would run "
            "again each time. Exhibit's checks write no .pyc files. Ask the user before you stop tracking them."
            % (len(names), "" if len(names) == 1 else "s", names[0])]


def _documents(root):
    """Create the project documents that are missing, as the skill asks."""
    from . import projectdocs, testdocs
    if not config.documents_on(root):
        return []
    if (testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file() and all(
            projectdocs.source(root, name).is_file() for name in projectdocs.DOCUMENTS):
        return []
    created = testdocs.init(root) + projectdocs.init(root)
    testdocs.build(root)
    projectdocs.build(root)
    return ["docs/ (%s)" % ", ".join(created)] if created else []


def team_rules(root):
    """Return the team's settings as rules, so the agent needn't read exhibit.yml and its guide."""
    try:
        path = config.find(root)
        data = config.load(root)
    except config.ConfigError as error:
        return ["Team settings: exhibit.yml has a problem, so the defaults apply: %s. Tell the user." % error]
    if not path:
        from . import skillchoice
        return ["Team settings: none (no exhibit.yml), so the defaults apply."] + skillchoice.rules(root)
    rules = ["Team settings from %s. Follow them, and never change them to get past a check:" % path.name]
    data_rules = data.get("data") or {}
    if data_rules.get("runner") not in (None, "auto"):
        rules.append("- Run queries with %s." % data_rules["runner"])
    for table, key in sorted((data_rules.get("keys") or {}).items()):
        rules.append("- %s: the key is %s." % (table, key))
    for item in data_rules.get("reconcile") or []:
        if isinstance(item, dict):
            rules.append("- Reconcile %s with %s on %s, both ways; up to %s keys may differ on each side." % (
                item.get("model"), item.get("against"), item.get("key"), item.get("tolerance", 0)))
    defaults = data_rules.get("defaults") or {}
    if "row_count_change" in defaults:
        rules.append("- Row count change: %s." % {"report": "explain any change", "must_equal": "any change is a FAIL"}.get(
            defaults["row_count_change"], "up to %s%% passes without explaining" % defaults["row_count_change"]))
    for name in ("key_unique", "key_not_null"):
        if defaults.get(name) is False:
            rules.append("- Leave out the %s check, and say so in the criteria." % name.replace("_", " "))
    if defaults.get("measure_checksum"):
        rules.append("- Check that each numeric measure you touch still adds up.")
    if data_rules.get("dbt_select"):
        rules.append("- dbt: select %s." % data_rules["dbt_select"])
    for rule in data_rules.get("never_done_if") or []:
        rules.append("- Never done while this fails, as its own criterion: %s." % rule)
    for name, value in sorted((data.get("code") or {}).items()):
        if value not in (None, "auto"):
            rules.append("- %s: `%s`" % ({"test_cmd": "Test with", "build_cmd": "Build with"}.get(name, name), value))
    for name, value in sorted((data.get("ui") or {}).items()):
        if value not in (None, "auto"):
            rules.append("- UI %s: %s" % (name, value))
    if data.get("documents") is False:
        rules.append("- The project documents are off: add and update nothing in docs/, and end without the Test round "
                     "and Documents updated lines.")
    from . import skillchoice
    rules += skillchoice.rules(root)
    if data.get("mask"):
        rules.append("- `exhibit.py run` masks the team's private patterns; keep them out of other files too.")
    known = {"version", "data", "code", "ui", "gate", "evidence_dir", "commit_evidence", "mask", "skills", "limits"}
    for name in sorted(set(data) - known):
        rules.append("- %s is for a newer Exhibit; leave it alone and mention it once." % name)
    if data.get("commit_evidence"):
        rules.append("- Task folders are shared through Git: keep anything private out of them.")
    return rules if len(rules) > 1 else ["Team settings: %s sets nothing that changes your checks." % path.name]


# --- Run a check -------------------------------------------------------------

def run_check(root, name, command, task=None, timeout=900, report=None, before=False, most=SHOWN_LINES, again=False,
              details=False, reads=None):
    """Run a read-only check, save its output with the exit code, and return (text to show, exit code).

    With details, return (text, exit code, saved log or None, Results: line or None) instead. Take those from here,
    never from the text: the command's own output is in it, and can hold lines that look like Exhibit's.

    The test counts come from a result file the tool wrote during the run: `report` (JUnit XML), or dbt's own.
    With before, it's a baseline: saved as 00-, which the gate expects to be older than the edit.
    If the same check already ran in this task and nothing has changed since (see unchanged.py), its saved result is
    given instead, unless again. With reads, the files the check reads, an edit to any other file doesn't count;
    exhibit.yml's reuse list, where it names this command, says instead.
    """
    root = Path(root)
    reads = declared_reads(root, command, reads)
    refused = safety.refusal(command, root)
    if refused:
        return (refused, 3, None, None) if details else (refused, 3)
    task = Path(task) if task else latest_task(evidence_dir(root))
    if task is None or not task.is_dir():
        raise TaskError("There's no task folder yet. Run: exhibit.py start \"<task title>\"")
    logs = task / "logs"
    logs.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "check"
    shown_command = masking.mask(command, masking.team_patterns(root))
    with _LOCK:  # checks can run at the same time: each takes its own number
        if not before and not again and not report:
            reused = _reuse(root, task, shown_command, reads)
            if reused:
                return reused if details else reused[:2]
        number = 1 + max([int(m.group(1)) for m in (re.match(r"(\d+)-", p.name) for p in logs.iterdir()) if m] or [0])
        log = logs / ("00-%s.log" % slug if before else "%02d-%s.log" % (number, slug))
        log.write_bytes(b"")
    start, files = (None, None) if before or report else unchanged.snapshot(root)  # baselines are never given again
    output, code, found = _execute(root, command, timeout, report)
    outcome = "stopped after %d seconds" % timeout if code is None else "exit code: %d" % code
    tail = [found, outcome] if found else [outcome]
    log.write_bytes(("$ %s\n%s\n%s\n" % (shown_command, output.rstrip("\n"), "\n".join(tail))).encode("utf-8"))
    with _LOCK:
        _remember(logs, log.name, found, RESULTS)  # the command's own output can end with a line like it
        if start and code is not None:  # if the check changed files, the state no longer matches, so it runs again
            _remember(logs, log.name, start)
            if reads:
                _remember(logs, start, unchanged.saved_files(files), FILES)
    lines, left = output.rstrip("\n").split("\n"), 0
    if code == 0:  # a failure is shown as it is
        lines, left = quiet(lines)
    if len(lines) > most:
        lines = ["... %d lines before these are in the file" % (len(lines) - most)] + lines[-most:]
    if left:
        lines = ["... %d progress and file list lines left out; they're in the file" % left] + lines
    saved = log.relative_to(task).as_posix()
    shown = "\n".join(lines + tail + ["Saved: %s" % saved])
    code = 1 if code is None else code
    return (shown, code, saved, found) if details else (shown, code)


def quiet(lines):
    """Leave out progress lines and long lists of built files. Return (the lines kept, how many were left out)."""
    kept, run, left = [], [], 0
    for line in lines + [""]:
        if BUILT_FILE.match(line):
            run.append(line)
            continue
        if len(run) >= LISTING:
            left += len(run)
        else:
            kept += run
        run = []
        if PROGRESS.match(line) and len(line.strip()) > 1:  # a lone . or x may be a value
            left += 1
        else:
            kept.append(line)
    return kept[:-1], left


_LOCK = threading.Lock()
STATES = ".unchanged.json"  # in logs/: the project's files when each check ran
RESULTS = ".results.json"  # in logs/: the Results: line Exhibit added to each log, or null


FILES = ".files.json"  # in logs/: for checks that say what they read, each file's content at a state


def declared_reads(root, command, reads=None):
    """The files a check reads: from exhibit.yml's reuse list if it names the command, else as given, else None."""
    words = " ".join(command.split())
    for entry in config.settings(root)[0]["reuse"]:
        if " ".join(entry["check"].split()) == words:
            return tuple(entry["reads"])
    return tuple(reads) if reads else None


def _reuse(root, task, command, reads=None):
    """Return (text, exit code, log, Results: line) from the newest saved run of this command if it passed and nothing
    has changed since, or nothing it reads, else None. A failure always runs again."""
    logs = Path(task) / "logs"
    try:
        states = json.loads((logs / STATES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    same = [check for check in saved_checks(task) if check[1] == command and not check[0].startswith("00-")]
    if not same or not isinstance(states, dict):
        return None
    name, _, code, result, _ = same[-1]
    when = (logs / name).stat().st_mtime
    if code != 0:
        return None
    if reads:  # it decides alone: it also sees edits to Git-ignored files the check reads
        if not unchanged.can_skip_reading(root, command, reads, _saved(logs, FILES).get(states.get(name)), when):
            return None
        why = "none of the files it reads (%s) has changed since it ran" % ", ".join(reads)
    elif unchanged.can_skip(root, command, states.get(name), when):
        why = "nothing has changed since it ran"
    else:
        return None
    lines = ["Not run again: %s. To run it anyway, add --again." % why]
    return ("\n".join(lines + ([result] if result else []) + ["exit code: %d" % code, "Saved: logs/%s" % name]), code,
            "logs/" + name, result)


def _saved(logs, file):
    try:
        found = json.loads((logs / file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _remember(logs, name, state, file=STATES):
    path = logs / file
    try:
        states = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        states = {}
    states[name] = state
    path.write_text(json.dumps(states, indent=None if file == FILES else 1) + "\n", encoding="utf-8")


def _execute(root, command, timeout, report=None):
    """Run a command; return (output with secrets masked, exit code, the Results: line or None)."""
    since = time.time()
    output, code = execute(root, command, timeout)
    output = masking.mask(tidy(root, output), masking.team_patterns(root))
    where = report or (results.DBT if results.is_dbt(command) else None)
    found = results.counts(Path(root) / where, since) if where else None
    if found is None and report:
        return output, code, "Results: none (%s wasn't written by this run, or can't be read)" % report
    return output, code, results.line(found, Path(where).as_posix()) if found else None


# --- Check again --------------------------------------------------------------

def saved_checks(task):
    """Return (log name, command, exit code, Results line) for each check `run` saved in a task folder."""
    found, logs = [], Path(task) / "logs"
    try:
        added = json.loads((logs / RESULTS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        added = {}
    added = added if isinstance(added, dict) else {}
    for log in sorted(logs.glob("*.log")) if logs.is_dir() else ():
        text = log.read_text(encoding="utf-8", errors="replace").rstrip("\n").split("\n")
        if len(text) < 2 or not text[0].startswith("$ "):
            continue
        end = re.match(r"exit code: (-?\d+)$", text[-1])
        if log.name in added:  # what Exhibit added, never a line of the command's own output
            result = added[log.name] if isinstance(added[log.name], str) else None
        else:  # saved before Exhibit kept the file
            result = text[-2] if text[-2].startswith("Results: ") else None
        report = re.search(r"\(from (.+)\)$", result) if result else None
        found.append((log.name, text[0][2:], int(end.group(1)) if end else None, result,
                      report.group(1) if report and report.group(1) != results.DBT else None))
    return found


def recheck(root, task=None, run=False, timeout=900):
    """List the saved checks; with run, run the safe ones again and compare. Returns (text, all the same)."""
    root = Path(root)
    task = Path(os.path.abspath(str(task))) if task else latest_task(evidence_dir(root))
    if task is None or not task.is_dir():
        raise TaskError("There's no task folder to check again.")
    checks = saved_checks(task)
    if not checks:
        return "%s has no checks saved by exhibit.py run." % task.name, True
    if not run:
        lines = ["Saved checks in %s (nothing was run):" % task.name]
        lines += ["- %s: %s" % (name, command) for name, command, _, _, _ in checks]
        return "\n".join(lines + ["Read them, then run them again with: exhibit.py recheck --run"]), True
    lines, same = ["Checked again, in %s:" % task.name], True
    for name, command, code, result, report in checks:
        refused = "has a masked secret in it" if masking.MASK in command else safety.reason(command, root)
        if refused:
            lines.append("- %s: NOT RUN, because it %s" % (name, refused))
            continue
        _, now_code, now_result = _execute(root, command, timeout, report)
        if now_code == code and (now_result or None) == result:
            lines.append("- %s: SAME (exit code %s%s)" % (name, code, "; " + result[9:] if result else ""))
        else:
            same = False
            lines.append("- %s: DIFFERENT. Saved: exit code %s%s. Now: %s%s" % (
                name, code, "; " + result[9:] if result else "",
                "stopped after %d seconds" % timeout if now_code is None else "exit code %d" % now_code,
                "; " + now_result[9:] if now_result else ""))
    return "\n".join(lines), same


def command_line(words):
    """Join the words after -- back into one command, quoted for this computer's shell."""
    if len(words) == 1:
        return words[0]
    if sys.platform == "win32":
        import subprocess
        return subprocess.list2cmdline(words)
    import shlex
    return " ".join(shlex.quote(word) for word in words)


# --- Finish ------------------------------------------------------------------

def finish(root, task=None, now=None):
    """Return the fingerprint and an EVIDENCE.md outline with one row per criterion."""
    root, now = Path(root), now or datetime.datetime.now().astimezone()
    task = Path(os.path.abspath(str(task))) if task else latest_task(evidence_dir(root))
    if task is None or not (task / "CRITERIA.md").is_file():
        raise TaskError("There's no CRITERIA.md in the latest task folder. Run: exhibit.py start \"<task title>\"")
    criteria = parse_criteria(task / "CRITERIA.md")
    if not criteria.numbers:
        raise TaskError("%s/CRITERIA.md has no numbered criteria." % task.name)
    head = (task / "CRITERIA.md").read_text(encoding="utf-8", errors="replace")
    title = (re.search(r"^#\s*Criteria\s*[—-]\s*(.+)$", head, re.M | re.I) or re.search(r"^#\s*(.+)$", head, re.M))
    by = re.search(r"^By:\s*(.+)$", head, re.M)
    value = fingerprint(root)
    try:
        where = task.relative_to(Path(os.path.abspath(str(root)))).as_posix()
    except ValueError:
        where = task.as_posix()
    lines = [
        "Fingerprint: %s" % value,
        "" if value != UNAVAILABLE else "The fingerprint is unavailable: write it as UNAVAILABLE.",
        "Write %s/EVIDENCE.md, one row per criterion. Each Proof file must be in the task folder; write | in a cell as \\|."
        % where,
        "",
        "# EXHIBIT — %s" % (title.group(1).strip() if title else task.name),
        "Fingerprint: %s" % value,
        "Completed: %s" % now.isoformat(timespec="seconds"),
        "By: %s" % (by.group(1).strip() if by else user_name(root)),
        "",
        "| # | Criterion | Check | Result | Proof |",
        "|---|-----------|-------|--------|-------|",
    ]
    for number in criteria.numbers:
        lines.append("| %d | %s | `<the command you ran>` | <PASS, FAIL or UNVERIFIED (why)> | <what it shows> · <logs/NN-name.log> |"
                     % (number, criteria.items[number].replace("|", "\\|")))
    lines += [
        "",
        "VERDICT: <from the rows: any FAIL is NOT DONE; else any UNVERIFIED is DONE WITH N UNVERIFIED; else DONE>",
        "Need to check separately: <#N and what to check, for each UNVERIFIED row; leave the line out if none>",
        "",
        "Then run: exhibit.py validate",
    ]
    return "\n".join(line for i, line in enumerate(lines) if line or i != 1)


def verdict_line(task):
    """Return the verdict the rows give, for validate to print."""
    evidence = parse_evidence(Path(task) / "EVIDENCE.md")
    if not evidence.rows:
        return None
    return "The rows give: %s" % expected_verdict(evidence.rows)
