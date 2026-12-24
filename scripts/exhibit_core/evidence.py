"""Read CRITERIA.md and EVIDENCE.md, and check them against the rules."""
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

HEADER = ["#", "criterion", "check", "result", "proof"]
PROOF_PATH = re.compile(r"[\w./-]+\.(?:csv|txt|log|png|jpg|json|sql|md)(?!\w)", re.IGNORECASE)
URL = re.compile(r"\w+://\S+")


@dataclass
class Criteria:
    numbers: List[int] = field(default_factory=list)
    items: Dict[int, str] = field(default_factory=dict)
    keep: Set[int] = field(default_factory=set)
    changed: List[str] = field(default_factory=list)


@dataclass
class Row:
    num: int
    criterion: str
    check: str
    result: str  # PASS, FAIL or UNVERIFIED; anything else is kept as written
    reason: Optional[str]
    proof: str
    proof_paths: List[str]


@dataclass
class Evidence:
    fingerprint: Optional[str] = None
    rows: List[Row] = field(default_factory=list)
    verdict: Optional[str] = None
    check_by_hand: List[int] = field(default_factory=list)
    needs: Optional[str] = None
    tables: int = 0
    table_lines: List[str] = field(default_factory=list)
    malformed: List[str] = field(default_factory=list)


@dataclass
class Problem:
    code: str
    message: str


def parse_criteria(path):
    criteria = Criteria()
    lines = _read_lines(path)
    in_list = not any(_field(line, "Request") is not None for line in lines)
    ended = False  # after the list, only the next number is a criterion, so none is dropped and other lists don't count
    for line in lines:
        changed = _field(line, "Changed")
        if _field(line, "Request") is not None:
            in_list = True
        elif changed is not None:
            ended = bool(criteria.numbers)
            criteria.changed.append(changed)
        elif _field(line, "Baselines") is not None:
            ended = bool(criteria.numbers)  # some agents put this line above the list
        elif in_list:
            match = re.match(r"\s*(\d+)\.\s+(.+)$", line)
            if match:
                number, text = int(match.group(1)), match.group(2).strip()
                if ended and number != max(criteria.numbers) + 1:
                    continue
                tag = re.match(r"\[\s*keep\s*\]\s*", text, re.IGNORECASE)
                if tag:
                    criteria.keep.add(number)
                    text = text[tag.end():]
                if number not in criteria.items:
                    criteria.numbers.append(number)
                criteria.items[number] = text
    return criteria


def parse_evidence(path):
    evidence = Evidence()
    in_table = False
    for line in _read_lines(path):
        cells = _cells(line) if "|" in line else []
        if [_plain(c).lower() for c in cells] == HEADER:
            evidence.tables += 1
            in_table = True
        elif in_table and not cells:
            in_table = False
        elif in_table:
            if not _is_separator(cells):
                _add_row(evidence, cells, line)
        if in_table:
            if evidence.tables == 1:
                evidence.table_lines.append(line.strip())
            continue
        for name in ("Fingerprint", "VERDICT", "Needs", "Need to check separately", "Check by hand"):
            value = _field(line, name)
            if value is None:
                continue
            if name == "Fingerprint":
                evidence.fingerprint = value or None
            elif name == "VERDICT":
                evidence.verdict = " ".join(value.upper().rstrip(".").split()) or None
            elif name == "Needs":
                evidence.needs = value or None
            elif name == "Need to check separately":
                evidence.check_by_hand = [int(n) for n in re.findall(r"#(\d+)", value)]
            else:  # the label used before 0.1.2
                evidence.check_by_hand = [int(n) for n in re.findall(r"\d+", value)]
    task = Path(path).parent
    for row in evidence.rows:
        row.proof_paths = [proof for proof in row.proof_paths if counts_as_proof(task, proof)]
    return evidence


def expected_verdict(rows):
    """Work out the verdict from the rows. BLOCKED can't be worked out."""
    results = [row.result for row in rows]
    if "FAIL" in results:
        return "NOT DONE"
    count = results.count("UNVERIFIED")
    return "DONE WITH %d UNVERIFIED" % count if count else "DONE"


def validate(evidence, criteria, task_dir):
    """Return every problem found, the most basic first."""
    problems = []

    def add(code, message):
        problems.append(Problem(code, message))

    if evidence.tables > 1:
        add("NO_TABLE", "EVIDENCE.md has %d evidence tables. Combine them into one." % evidence.tables)
    elif not evidence.rows and not evidence.malformed:
        add("NO_TABLE", "EVIDENCE.md has no valid table. Use the template in skills/exhibit/templates/EVIDENCE.md.")
    if evidence.verdict is None:
        add("NO_VERDICT", "EVIDENCE.md has no verdict. Add a VERDICT: line worked out from the table.")

    for line in evidence.malformed:
        add("BAD_RESULT", "this row can't be read: %s. It needs a number and five cells. Write | inside a cell as \\|." % line)
    for row in evidence.rows:
        if row.result not in ("PASS", "FAIL", "UNVERIFIED"):
            add("BAD_RESULT", 'row #%d has the result "%s". Use PASS, FAIL or UNVERIFIED (<reason>).' % (row.num, row.result))
        elif row.result == "UNVERIFIED" and not row.reason:
            add("UNVERIFIED_NO_REASON", "row #%d is UNVERIFIED without a reason. Say why it couldn't be checked." % row.num)

    if criteria is None or not criteria.numbers:
        add("UNCOVERED_CRITERIA", "CRITERIA.md is missing or has no numbered criteria. Write one on each line, such as: 1. The total is right")
    else:
        covered = {row.num for row in evidence.rows}
        missing = ["#%d" % n for n in criteria.numbers if n not in covered]
        if missing:
            add("UNCOVERED_CRITERIA", "criteria %s have no evidence rows. Add rows or mark them UNVERIFIED with a reason." % ", ".join(missing))

    for row in evidence.rows:
        for proof in row.proof_paths:
            if not _is_proof_file(Path(task_dir), proof):
                add("MISSING_PROOF", "row #%d cites %s, which doesn't exist in the task folder. Re-run the check and save its output." % (row.num, proof))

    if evidence.verdict is not None:
        _check_verdict(evidence, add)
    return problems


def validate_task(task_dir):
    """Read a task folder and validate it. Missing files count as problems."""
    task_dir = Path(task_dir)
    evidence = parse_evidence(task_dir / "EVIDENCE.md") if (task_dir / "EVIDENCE.md").is_file() else Evidence()
    criteria = parse_criteria(task_dir / "CRITERIA.md") if (task_dir / "CRITERIA.md").is_file() else None
    return validate(evidence, criteria, task_dir) + _writing_sql(task_dir) + _secrets(task_dir)


def _secrets(task_dir):
    """A secret in a task folder is a problem: the folder may be shared. Only certain formats count."""
    from .masking import find
    found = []
    for path in sorted(task_dir.rglob("*")) if task_dir.is_dir() else ():
        if not path.is_file() or path.suffix.lower() in BINARY or path.stat().st_size > 20 * 1024 * 1024:
            continue
        kind = find(path.read_text(encoding="utf-8", errors="replace"))
        if kind:
            found.append(Problem("SECRET_IN_EVIDENCE", "%s holds %s. Remove it from the file, and tell the user it may need "
                                                     "replacing." % (path.relative_to(task_dir).as_posix(), kind)))
    return found


BINARY = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".xlsx", ".docx", ".zip", ".parquet", ".duckdb"}


def _writing_sql(task_dir):
    """Checks must only read. A saved query that changes data is a problem, even if it was never run."""
    from .safety import sql_writes
    found = []
    for path in sorted(task_dir.rglob("*.sql")) if task_dir.is_dir() else ():
        why = sql_writes(path.read_text(encoding="utf-8", errors="replace"))
        if why:
            found.append(Problem("WRITES_DATA", "%s %s. Checks must only read: change it to a query that reads, and "
                                                "don't run the old one." % (path.relative_to(task_dir).as_posix(), why)))
    return found


def _check_verdict(evidence, add):
    verdict = evidence.verdict
    if verdict == "BLOCKED":
        if not evidence.needs:
            add("VERDICT_MISMATCH", "the verdict is BLOCKED but there is no Needs: line. Say what you need from the human.")
        return
    expected = expected_verdict(evidence.rows)
    if not evidence.rows or verdict == expected:
        return
    if verdict == "DONE" and expected != "DONE":
        bad = next(row for row in evidence.rows if row.result == ("FAIL" if expected == "NOT DONE" else "UNVERIFIED"))
        add("VERDICT_MISMATCH", "verdict says DONE but row #%d is %s. Fix the issue or change the verdict." % (bad.num, bad.result))
    else:
        add("VERDICT_MISMATCH", 'verdict says "%s" but the rows give "%s". Change the verdict.' % (verdict, expected))


def _read_lines(path):
    return Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()


def _plain(text):
    """Remove bold markers and code ticks from around a value."""
    return text.strip("*` \t")


def _field(line, name):
    """Return the value of a 'Name: value' line, or None. Bold is allowed."""
    match = re.match(r"\s*\**\s*%s\s*\**\s*:\s*(.*)$" % re.escape(name), line, re.IGNORECASE)
    return _plain(match.group(1)) if match else None


def _cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def _is_separator(cells):
    return all(re.fullmatch(r":?-+:?", cell) for cell in cells)


def _add_row(evidence, cells, line):
    number = re.fullmatch(r"#?(\d+)", _plain(cells[0]))
    if len(cells) != len(HEADER) or not number:
        evidence.malformed.append(line.strip())
        return
    result, reason = _result(_plain(cells[3]))
    evidence.rows.append(Row(
        int(number.group(1)), cells[1], cells[2], result, reason, cells[4], _proof_paths(cells[4]),
    ))


def _result(text):
    if text.upper() in ("PASS", "FAIL", "UNVERIFIED"):
        return text.upper(), None
    match = re.fullmatch(r"UNVERIFIED[\s*]*\((.*)\)", text, re.IGNORECASE)
    if match:
        return "UNVERIFIED", match.group(1).strip() or None
    return text, None


def _proof_paths(proof):
    text = URL.sub(" ", proof).replace("\\", "/")
    return list(dict.fromkeys(PROOF_PATH.findall(text)))


def counts_as_proof(task_dir, proof):
    """A path in a Proof cell is a citation if it names a folder, such as logs/02-tests.log, or the file exists.
    So plain words like "init.md" aren't read as missing proof, while a made-up logs/ or q/ path still is."""
    return "/" in proof or _is_proof_file(Path(task_dir), proof)


def _is_proof_file(task_dir, proof):
    """True if the file exists and is inside the task folder."""
    folder = task_dir.resolve()
    path = (folder / proof).resolve()
    return folder in path.parents and path.is_file()
