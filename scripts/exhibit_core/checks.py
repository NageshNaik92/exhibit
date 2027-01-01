"""Run every check that CRITERIA.md names, in one command, and write EVIDENCE.md from what they show.

Under a criterion, `test: <command>` proves it by its exit code, so Exhibit fills in that row itself. `check: <command>`
shows something that has to be read, so the agent says what it proves with `exhibit.py results`. `[baseline]` after
either word means it's also run before the first edit.
"""
import datetime
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from . import config, tasks, unchanged
from .shell import cmd_path_notes
from .evidence import _proof_paths, counts_as_proof, parse_criteria, validate_task
from .fingerprint import fingerprint

LINE = re.compile(r"\s+(?:[-*]\s+)?`?(test|check)\s*((?:\[(?:baseline|reads:[^\]]*)\]\s*)*)\s*:\s*(.+?)\s*$", re.I)
READS = re.compile(r"\[reads:([^\]]*)\]", re.I)
STATE = "verify.json"
SHOWN = 12  # lines of each check's output
RESULT = re.compile(r"\s*#?(\d+)\s*[:.]?\s+(PASS|FAIL|UNVERIFIED)\b[\s:—-]*(.*)$", re.I | re.S)


@dataclass
class Check:
    command: str
    kind: str  # test or check
    baseline: bool
    numbers: List[int] = field(default_factory=list)
    reads: Optional[tuple] = None  # the files it reads, if every criterion that runs it says; None: any file
    said: int = 0  # how many of its lines named them
    lines: int = 0  # how many lines run it

    @property
    def name(self):
        return "c" + "-".join(str(n) for n in self.numbers[:6])


def parse(criteria_path):
    """Return the checks in CRITERIA.md. The same command under several criteria is one check."""
    found, number = {}, None
    for line in Path(criteria_path).read_text(encoding="utf-8", errors="replace").splitlines():
        item = re.match(r"\s*(\d+)\.\s+\S", line)
        if item:
            number = int(item.group(1))
            continue
        match = LINE.match(line)
        if not match or number is None:
            continue
        kind, command = match.group(1).lower(), match.group(3)
        if len(command) > 1 and command[0] == command[-1] == "`":
            command = command[1:-1]
        check = found.setdefault((kind, command), Check(command, kind, False))
        check.baseline = check.baseline or "[baseline]" in match.group(2).lower()
        reads = READS.search(match.group(2))
        if reads:
            check.said += 1
            check.reads = tuple(sorted(set(check.reads or ()) | {r.strip() for r in reads.group(1).split(",") if r.strip()}))
        check.lines += 1
        if number not in check.numbers:
            check.numbers.append(number)
    for check in found.values():  # one line that doesn't say means it may read anything
        if check.said != check.lines or not check.reads:
            check.reads = None
    return list(found.values())


def baseline(root, task=None, timeout=900):
    """Before the first edit: run the checks marked [baseline]. Returns (text, all ran)."""
    task = _task(root, task)
    wanted = [check for check in parse(task / "CRITERIA.md") if check.baseline]
    if not wanted:
        return "No check in CRITERIA.md is marked [baseline].", False
    lines, _, refused = _run(root, task, wanted, timeout, before=True)
    return "\n".join(cmd_path_notes(root, wanted) + lines + ["Baselines saved in %s/logs/. Now make the change." % task.name]), not refused


def verify(root, task=None, timeout=900, documents=None, again=False):
    """After the last edit: run every check, update the documents and write EVIDENCE.md. Returns (text, all well)."""
    root, task = Path(root), _task(root, task)
    criteria = parse_criteria(task / "CRITERIA.md")
    if not criteria.numbers:
        raise tasks.TaskError("%s/CRITERIA.md has no numbered criteria." % task.name)
    # Builds and tests go first, so that the queries read what was just built.
    wanted = sorted(parse(task / "CRITERIA.md"), key=lambda check: check.kind != "test")
    lines, ran, _ = _run(root, task, wanted, timeout, again=again)
    added = _register(root, task, criteria, wanted)
    document_lines, documents_fine = documents() if documents else ([], True)
    rows = {}
    for number in criteria.numbers:
        mine = [item for item in ran if number in item["numbers"]]
        row = {"criterion": criteria.items[number], "checks": [item["command"] for item in mine],
               "logs": [item["log"] for item in mine if item["log"]], "result": None, "says": ""}
        failed = [item for item in mine if item["kind"] == "test" and item["code"] != 0]
        if failed:
            row["result"], row["says"] = "FAIL", _outcome(failed[0])
        elif mine and all(item["kind"] == "test" for item in mine):
            row["result"], row["says"] = "PASS", "; ".join(_outcome(item) for item in mine)
        rows[str(number)] = row
    state = {"fingerprint": fingerprint(root), "rows": rows,
             "documents": [line for line in document_lines if line.startswith(("Round ", "Test round:", "Documents updated:"))]}
    (task / STATE).write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    text = cmd_path_notes(root, wanted) + lines + added + document_lines
    open_rows = [n for n in criteria.numbers if rows[str(n)]["result"] is None]
    if open_rows:
        text += ["", "Still for you to judge: %s. Read the output above, then say what each one shows, all in one command:"
                 % ", ".join("#%d" % n for n in open_rows),
                 "exhibit.py results %s" % " ".join("'%d PASS <what it shows>'" % n for n in open_rows),
                 "Use FAIL if it isn't met, or UNVERIFIED <why> if nothing here proves it. For a screenshot, end with its "
                 "path, such as shots/3-export.png."]
        return "\n".join(text), documents_fine and not any(row["result"] == "FAIL" for row in rows.values())
    written, fine = _write(root, task, state)
    return "\n".join(text + [""] + written), documents_fine and fine


def results(root, said, task=None):
    """Fill in the rows the agent judged, then write and check EVIDENCE.md. Returns (text, no problems)."""
    task = _task(root, task)
    try:
        state = json.loads((task / STATE).read_text(encoding="utf-8"))
        rows = state["rows"]
    except (OSError, ValueError, KeyError):
        raise tasks.TaskError("Run exhibit.py verify first.")
    if state["fingerprint"] != fingerprint(root):
        raise tasks.TaskError("Files changed since exhibit.py verify. Run it again, then give the results.")
    for text in said:
        match = RESULT.match(text)
        if not match or match.group(1) not in rows:
            raise tasks.TaskError("Can't read %r. Write it as '3 PASS 1,204 rows before and after', with a criterion's number."
                                  % text)
        row, result, says = rows[match.group(1)], match.group(2).upper(), " ".join(match.group(3).split())
        if row["result"] == "FAIL" and result == "PASS":
            raise tasks.TaskError("#%s can't be PASS: %s." % (match.group(1), row["says"]))
        if not says:
            raise tasks.TaskError("#%s needs %s after %s." % (match.group(1), "a reason" if result == "UNVERIFIED" else
                                                              "what the check showed", result))
        if result == "PASS" and not row["logs"] and not any(counts_as_proof(task, p) for p in _proof_paths(says)):
            raise tasks.TaskError("#%s has no check that ran, so it needs a proof file, such as shots/3-export.png, or "
                                  "UNVERIFIED and why." % match.group(1))
        row["result"], row["says"] = result, says
    missing = ["#" + number for number, row in rows.items() if row["result"] is None]
    if missing:
        raise tasks.TaskError("Still without a result: %s. Give them all in one command." % ", ".join(missing))
    written, fine = _write(root, task, state)
    return "\n".join(written), fine


# --- Running -------------------------------------------------------------------

def _task(root, task):
    folder = Path(os.path.abspath(str(task))) if task else tasks.latest_task(tasks.evidence_dir(Path(root)))
    if folder is None or not (folder / "CRITERIA.md").is_file():
        raise tasks.TaskError("There's no CRITERIA.md in the latest task folder. Run: exhibit.py start \"<task title>\"")
    return folder


def _run(root, task, wanted, timeout, before=False, again=False):
    """Run the checks, rounds.parallel at a time: tests (builds among them) first, then the queries that read what
    they built. Database commands run one by one, in order, after the rest of their stage. A check that fails while
    others run is run again alone, and that result counts."""
    def one(check, alone=False):
        return tasks.run_check(root, check.name, check.command, task, timeout, before=before, most=SHOWN,
                               again=again or alone, details=True, reads=check.reads)
    workers = config.settings(root)[0]["rounds"]["parallel"]
    outcomes = {}
    for stage in ("test", "check"):
        mine = [check for check in wanted if (check.kind == "test") == (stage == "test")]
        together = [check for check in mine if not unchanged.DATABASE.search(check.command)] if workers > 1 else []
        if len(together) > 1:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                outcomes.update(zip(map(id, together), pool.map(one, together)))
            for check in together:
                if outcomes[id(check)][1] not in (0, 3):  # 3: refused, which isn't about other checks
                    outcomes[id(check)] = one(check, alone=True)
        for check in mine:
            if id(check) not in outcomes:
                outcomes[id(check)] = one(check)
    lines, ran, refused = [], [], False
    for check in wanted:
        shown, code, saved, found = outcomes[id(check)]  # from the runner, not the text: see run_check
        result = re.fullmatch(r"Results: (?!none)(.+?)(?: \(from .+\))?", found or "")
        refused = refused or not saved
        command = check.command if len(check.command) <= 90 else check.command[:87] + "..."  # the agent wrote it
        lines.append("%s  %s\n%s" % (", ".join("#%d" % n for n in check.numbers), command, shown))
        ran.append({"numbers": check.numbers, "kind": check.kind, "command": check.command, "code": code,
                    "log": saved, "results": result.group(1) if result else None})
    return lines, ran, refused


def _outcome(item):
    if not item["log"]:
        return "Exhibit didn't run the command, because checks must only read"
    return ("%s, " % item["results"] if item["results"] else "") + "exit code %d" % item["code"]


# --- Project documents -----------------------------------------------------------

def _register(root, task, criteria, wanted):
    """Add the request to requirements.csv, and a test case for each [keep] criterion proved by an exit code."""
    from . import testdocs
    if (not criteria.keep or not config.documents_on(root)
            or not (testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file()):
        return []
    tests = {number: check for check in wanted if check.kind == "test" for number in check.numbers}
    lines = ["Note: #%d is [keep] but has no test: line, so it isn't a test case. Give it a command that fails when the "
             "criterion is false, or drop [keep]." % n for n in sorted(criteria.keep) if n not in tests]
    keep = [n for n in sorted(criteria.keep) if n in tests]
    private = [n for n in keep if tasks.evidence_dir(Path(root)).name in tests[n].command]
    lines += ["Note: #%d's test is in the private task folder. Move it to docs/testing/checks/ to keep it." % n for n in private]
    keep = [n for n in keep if n not in private]
    if not keep:
        return lines
    head = (task / "CRITERIA.md").read_text(encoding="utf-8", errors="replace")
    request = _line(head, "Request") or task.name
    title = re.search(r"^#\s*Criteria\s*[—-]\s*(.+)$", head, re.M | re.I)
    by, today = _line(head, "By") or tasks.user_name(root), datetime.date.today().isoformat()
    docs = testdocs.load(root)
    need = next((row for row in docs.requirements if row["Requirement"] == request and row["Status"] == "Active"), None)
    if need is None:
        need = {"ID": testdocs.next_id(docs.requirements, testdocs.REQUIREMENTS), "Requirement": request,
                "Source": "User request", "Status": "Active", "Added by": by, "Added on": today}
        docs.requirements.append(need)
        lines.append("Added %s: %s" % (need["ID"], request))
    for n in keep:
        command = re.sub(r"^(?:python3(?:\.\d+)?|py(?:\s+-3(?:\.\d+)?)?)(?=\s)", "python", tests[n].command)
        same = [row for row in docs.cases if row["Test case"] == criteria.items[n] and row["Status"] == "Active"]
        case = next((row for row in same if row["Steps or command"] == command), None)
        if case is None and len(same) == 1 and same[0]["Type"] == "Automated":
            case = same[0]  # the criterion's command changed: one case, not a duplicate
            lines.append("Updated %s for #%d: it ran %s, now %s" % (case["ID"], n, case["Steps or command"], command))
            case["Steps or command"] = command
        if case is None:
            case = {"ID": testdocs.next_id(docs.cases, testdocs.CASES), "Requirements": need["ID"],
                    "Area": title.group(1).strip() if title else task.name, "Test case": criteria.items[n],
                    "Type": "Automated", "Steps or command": command, "Expected result": "exit code 0", "Status": "Active",
                    "Added by": by, "Added on": today}
            docs.cases.append(case)
            lines.append("Added %s for #%d" % (case["ID"], n))
        elif need["ID"] not in testdocs.linked(case):
            case["Requirements"] += ", " + need["ID"]
    testdocs.save(docs)
    return lines


def _line(text, name):
    found = re.search(r"^%s:\s*(.+)$" % name, text, re.M)
    return found.group(1).strip() if found else None


# --- EVIDENCE.md -------------------------------------------------------------------

def _write(root, task, state):
    head = (task / "CRITERIA.md").read_text(encoding="utf-8", errors="replace")
    title = re.search(r"^#\s*Criteria\s*[—-]\s*(.+)$", head, re.M | re.I)
    lines = ["# EXHIBIT — %s" % (title.group(1).strip() if title else task.name),
             "Fingerprint: %s" % state["fingerprint"],
             "Completed: %s" % datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
             "By: %s" % (_line(head, "By") or tasks.user_name(root)), "",
             "| # | Criterion | Check | Result | Proof |", "|---|-----------|-------|--------|-------|"]
    for number, row in state["rows"].items():
        unverified = row["result"] == "UNVERIFIED"
        check = "; ".join("`%s`" % c for c in row["checks"]) or ("—" if unverified else "Looked at the proof file")
        reason = row["says"].replace("(", "[").replace(")", "]")
        cited = set() if unverified else set(_proof_paths(row["says"]))  # a log the agent cited is named once
        proof = " · ".join(([] if unverified else [row["says"]]) + [log for log in row["logs"] if log not in cited]) or "—"
        lines.append("| %s | %s | %s | %s | %s |" % tuple(
            cell.replace("|", "\\|") for cell in (number, row["criterion"], check,
                                                 "UNVERIFIED (%s)" % reason if unverified else row["result"], proof)))
    path = task / "EVIDENCE.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    verdict = tasks.verdict_line(task).split(": ", 1)[1]
    ending = ["VERDICT: %s" % verdict]
    left = ["#%s %s" % (n, row["criterion"]) for n, row in state["rows"].items() if row["result"] == "UNVERIFIED"]
    after = ["Need to check separately: %s" % "; ".join(left)] if left else []
    path.write_text("\n".join(lines + [""] + ending + after) + "\n", encoding="utf-8")
    problems = validate_task(task)
    text = ["Wrote %s/EVIDENCE.md." % task.name]
    text += ["%s: %s" % (problem.code, problem.message) for problem in problems]
    rounds = [re.sub(r"^Round \S+:", "Test round:", line).rstrip(".") for line in state["documents"]]
    text += ["End your message with:"] + ending + rounds + after
    return text, not problems and verdict != "NOT DONE"
