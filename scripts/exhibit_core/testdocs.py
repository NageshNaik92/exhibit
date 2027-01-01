"""The test documents: requirements, test cases and test rounds.

The text files in docs/testing/ are the source of truth. The workbook and the
Markdown report are built from them. Changes that people make in the workbook
are read back before it is rebuilt.
"""
import csv
import hashlib
import io
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from . import xlsx
from .fingerprint import UNAVAILABLE, fingerprint, matches

LAYOUT = "1"  # raise this when the workbook's design changes, so that it gets rebuilt
FOLDER = "docs/testing"
WORKBOOK, REPORT = "Test-Cases.xlsx", "Test-Report.md"
REQUIREMENTS, CASES, RESULTS = "Requirements", "Test cases", "Round results"
BASE_SHEET = "_exhibit"
ACCEPTED, ACCEPTED_SHEET = "accepted", "Accepted unproved"
ACCEPTED_COLUMNS = ["Date", "Who", "Reason", "What wasn't proved", "Version", "Code fingerprint"]
FILES = {REQUIREMENTS: "requirements.csv", CASES: "test-cases.csv"}
COLUMNS = {
    REQUIREMENTS: ["ID", "Requirement", "Source", "Status", "Added by", "Added on"],
    CASES: ["ID", "Requirements", "Area", "Test case", "Type", "Steps or command", "Expected result",
            "Status", "Added by", "Added on"],
    RESULTS: ["Round", "Test case", "Recorded by", "Result", "Actual result", "Tester", "Tested on", "Notes"],
}
KEYS = {REQUIREMENTS: ("ID",), CASES: ("ID",), RESULTS: ("Round", "Test case")}
PREFIX = {REQUIREMENTS: "REQ", CASES: "TC"}
OPTIONAL = {"Source", "Area"}
CHOICES = {"Status": ["Active", "Retired"], "Type": ["Automated", "Manual"], "Result": ["PASS", "FAIL", "NOT RUN"]}
COMMAND, PERSON = "Command", "Person"
INPUTS = ("Result", "Actual result", "Tester", "Tested on", "Notes")
ATTRIBUTES = """# Created by Exhibit. Lets two branches both add rows.
*.csv merge=union text eol=lf
*.json text eol=lf
"""
# Built from the text files, so Git keeps only the text and two branches never clash over them.
BUILT = ("testing/Test-Cases.xlsx", "testing/Test-Report.md", "architecture/Architecture.docx", "deployment/Deployment.docx")
IGNORE_NOTE = "# Created by Exhibit. Built from the text files next to them: run exhibit.py docs build to make them."


class DocsError(Exception):
    """Something the user has to fix. The message says what to do."""


@dataclass
class TestDocs:
    folder: Path
    tables: Dict[str, List[dict]] = field(default_factory=lambda: {REQUIREMENTS: [], CASES: []})
    rounds: List[dict] = field(default_factory=list)  # oldest first
    round_paths: Dict[str, Path] = field(default_factory=dict)  # where each round's file is
    accepted: List[dict] = field(default_factory=list)  # oldest first

    @property
    def requirements(self):
        return self.tables[REQUIREMENTS]

    @property
    def cases(self):
        return self.tables[CASES]


# --- Text files -----------------------------------------------------------

def folder_of(root):
    return Path(root) / FOLDER


def init(root):
    """Create whatever is missing. Return the names of the files created."""
    folder = folder_of(root)
    files = {name: _csv_text(COLUMNS[table], []) for table, name in FILES.items()}
    files[".gitattributes"] = ATTRIBUTES
    created = []
    for name, text in files.items():
        if not (folder / name).exists():
            write_text(folder / name, text)
            created.append(name)
    if ignore_built(root):
        created.append(".gitignore")
    return created


def ignore_built(root):
    """Add the built files to docs/.gitignore, keeping what's there. Return True if anything was added."""
    path = Path(root) / "docs" / ".gitignore"
    try:
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
    except (OSError, UnicodeDecodeError):
        return False
    have = {line.strip() for line in text.splitlines()}
    missing = ["/" + name for name in BUILT if "/" + name not in have and name not in have]
    if not missing:
        return False
    if text and not text.endswith("\n"):
        text += "\n"
    if IGNORE_NOTE not in text:
        missing.insert(0, ("\n" if text else "") + IGNORE_NOTE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def load(root):
    docs = TestDocs(folder_of(root))
    for table, name in FILES.items():
        path = docs.folder / name
        if not path.is_file():
            raise DocsError("%s/%s doesn't exist. Run: exhibit.py docs init" % (FOLDER, name))
        docs.tables[table] = _load_csv(path, COLUMNS[table])
    rounds = docs.folder / "rounds"
    paths = sorted(rounds.glob("*.json")) + sorted(rounds.glob("*/*.json"))  # each person's folder, and the old flat one
    docs.rounds = [_load_round(path) for path in paths]
    docs.round_paths = {record["round"]: path for record, path in zip(docs.rounds, paths)}
    # Rounds in the same minute are named base, base-2, base-3 ... so a longer name is a later round.
    docs.rounds.sort(key=lambda record: (record["date"], len(record["round"]), record["round"]))
    docs.accepted = load_accepted(root)
    return docs


def save(docs):
    for table, name in FILES.items():
        write_text(docs.folder / name, _csv_text(COLUMNS[table], docs.tables[table]))
    for record in docs.rounds:
        save_round(docs, record)


def save_round(docs, record):
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    path = docs.round_paths.get(record["round"]) or docs.folder / "rounds" / person(record["by"]) / (record["round"] + ".json")
    docs.round_paths[record["round"]] = path
    write_text(path, text)


def keep_rounds(docs, by, keep):
    """Delete all but this person's newest keep rounds, from their own folder only. Return the names deleted.

    An older round is kept while it holds a test case's latest result, such as a check a person did by hand, so no
    result is lost."""
    if not keep:
        return []
    folder = docs.folder / "rounds" / person(by)
    theirs = [r for r in docs.rounds if docs.round_paths.get(r["round"], Path()).parent == folder]
    needed = {name for _, name in latest_results(docs).values()}
    old = [r for r in theirs[:-keep] if r["round"] not in needed]  # docs.rounds is oldest first
    for record in old:
        docs.round_paths.pop(record["round"]).unlink()
        docs.rounds.remove(record)
    return [record["round"] for record in old]


def person(by):
    """The folder name for a person: their name in lowercase ASCII, without '(computer login)' and the like."""
    plain = unicodedata.normalize("NFKD", str(by).split(" (")[0]).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub("[^a-z0-9]+", "-", plain).strip("-") or "unknown"


def write_text(path, text):
    """Write only if the content changed, whatever its line endings."""
    if not _same_text(path, text):
        replace(path, text.encode("utf-8"))


def _same_text(path, text):
    return path.is_file() and path.read_bytes().replace(b"\r\n", b"\n") == text.encode("utf-8")


def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes(data)
        os.replace(str(temporary), str(path))
    except PermissionError:
        raise DocsError("%s can't be written. If it's open in another program, close it and try again." % path.name)
    finally:
        if temporary.exists():
            temporary.unlink()


def _csv_text(columns, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([row[name] for name in columns] for row in rows)
    return out.getvalue()


def _load_csv(path, columns):
    name = "%s/%s" % (FOLDER, path.name)
    rows = []
    try:
        text = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
        reader = csv.reader(io.StringIO(text), strict=True)
        for cells in reader:
            if any(cell.strip() for cell in cells):
                rows.append((reader.line_num, [cell.strip() for cell in cells]))
    except (UnicodeDecodeError, csv.Error) as error:
        raise DocsError("%s can't be read: %s" % (name, error))
    if not rows or rows[0][1] != columns:
        raise DocsError("%s must start with the line: %s" % (name, ",".join(columns)))
    for line, cells in rows[1:]:
        if len(cells) != len(columns):
            raise DocsError(
                "%s, line %d has %d values instead of %d. Put a value that contains a comma in double quotes, "
                'and write " inside it as "".' % (name, line, len(cells), len(columns)))
    return [dict(zip(columns, cells)) for _, cells in rows[1:]]


def _load_round(path):
    try:
        record = json.loads(path.read_text(encoding="utf-8-sig"))
        if record["round"] != path.stem:
            raise ValueError("its round name isn't the same as its file name")
        for name in ("date", "by", "version", "fingerprint", "scope", "note"):
            record[name] = str(record.get(name, ""))
        record["results"] = [
            {name: str(item.get(name, "")) for name in COLUMNS[RESULTS][1:]} for item in record["results"]
        ]
        return record
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise DocsError("%s/rounds/%s can't be read: %s" % (FOLDER, path.name, error))


def load_accepted(root):
    """Return the user's decisions to accept work that wasn't proved, oldest first."""
    found = []
    for path in sorted((folder_of(root) / ACCEPTED).glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8-sig"))
            unproved = record["not proved"]
            record = {name: str(record[name]) for name in ("date", "by", "reason", "version", "fingerprint")}
            record["not proved"] = [str(item) for item in unproved]
            record["name"] = path.stem  # the ledger names the decision it recorded by this
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise DocsError("%s/%s/%s can't be read: %s" % (FOLDER, ACCEPTED, path.name, error))
        found.append(record)
    return sorted(found, key=lambda record: record["date"])


def linked(case):
    """Return the IDs of the requirements that a test case covers."""
    return [name for name in re.split(r"[,;\s]+", case["Requirements"]) if name]


def next_id(rows, table):
    found = (re.fullmatch(PREFIX[table] + r"-(\d+)", row["ID"]) for row in rows)
    return "%s-%03d" % (PREFIX[table], max([int(m.group(1)) for m in found if m] or [0]) + 1)


# --- Status ---------------------------------------------------------------

def latest_results(docs):
    """Return {case ID: (result, round)} from the newest round that ran each case."""
    latest = {}
    for record in docs.rounds:
        for item in record["results"]:
            if item["Result"] in ("PASS", "FAIL"):
                latest[item["Test case"]] = (item["Result"], record["round"])
    return latest


def requirement_status(docs, requirement, latest):
    """Return (status, active test cases) for one requirement."""
    cases = [c for c in docs.cases if c["Status"] == "Active" and requirement["ID"] in linked(c)]
    results = {latest.get(case["ID"], ("NOT RUN", ""))[0] for case in cases}
    if requirement["Status"] == "Retired":
        return "Retired", cases
    if not cases:
        return "NO TESTS", cases
    if "FAIL" in results:
        return "FAIL", cases
    if results == {"PASS", "NOT RUN"}:
        return "PARTLY TESTED", cases
    return results.pop(), cases


def round_counts(record):
    """Return (passed, failed, not run)."""
    results = [item["Result"] for item in record["results"]]
    return tuple(results.count(value) for value in CHOICES["Result"])


def round_outcome(record):
    passed, failed, waiting = round_counts(record)
    if failed:
        return "FAILED"
    return "INCOMPLETE" if waiting or not passed else "PASSED"


# --- Checks ---------------------------------------------------------------

def problems(docs):
    """Return everything that is wrong in the text files."""
    return _table_problems(docs) + _link_problems(docs) + _round_problems(docs)


def _table_problems(docs):
    found = []
    for table in (REQUIREMENTS, CASES):
        seen = set()
        for row in docs.tables[table]:
            name = row["ID"] or "A row without an ID"
            if not re.fullmatch(PREFIX[table] + r"-\d{3,}", row["ID"]):
                found.append("%s in %s: IDs look like %s-001." % (name, FILES[table], PREFIX[table]))
            elif row["ID"] in seen:
                found.append("%s is used twice in %s. Give the newer row the ID %s."
                             % (name, FILES[table], next_id(docs.tables[table], table)))
            seen.add(row["ID"])
            for column in COLUMNS[table][1:]:
                if column in CHOICES and row[column] not in CHOICES[column]:
                    found.append('%s has the %s "%s". Use %s.' % (name, column.lower(), row[column], " or ".join(CHOICES[column])))
                elif not row[column] and column not in OPTIONAL:
                    found.append('%s has no "%s".' % (name, column))
    return found


def _link_problems(docs):
    found, known = [], {row["ID"] for row in docs.requirements}
    for case in docs.cases:
        found += ["%s points to %s, which doesn't exist." % (case["ID"], name) for name in linked(case) if name not in known]
    for requirement in docs.requirements:
        if requirement_status(docs, requirement, {})[0] == "NO TESTS":
            found.append("%s has no active test case." % requirement["ID"])
    return found


def _round_problems(docs):
    found, cases = [], {row["ID"] for row in docs.cases}
    for record in docs.rounds:
        for item in record["results"]:
            where = "%s in round %s" % (item["Test case"], record["round"])
            if item["Test case"] not in cases:
                found.append("%s isn't in %s. Retire test cases instead of deleting them." % (where, FILES[CASES]))
            if item["Result"] not in CHOICES["Result"]:
                found.append('%s has the result "%s". Use PASS, FAIL or NOT RUN.' % (where, item["Result"]))
            elif item["Result"] != "NOT RUN" and not item["Tester"]:
                found.append("%s is %s, but doesn't say who tested it." % (where, item["Result"]))
    return found


def notes(root, docs):
    """Return what's worth knowing but isn't an error."""
    if not docs.rounds:
        return ["No test round has been recorded yet. Run: exhibit.py docs round"]
    found, last, current = [], docs.rounds[-1], fingerprint(root)
    if UNAVAILABLE in (current, last["fingerprint"]):
        found.append("Can't tell whether the latest round tested the current code.")
    elif not matches(last["fingerprint"], current):
        found.append("The code has changed since the latest round (%s)." % last["round"])
    latest = latest_results(docs)
    active = [case["ID"] for case in docs.cases if case["Status"] == "Active"]
    failing = [name for name in active if latest.get(name, ("",))[0] == "FAIL"]
    waiting = [name for name in active if name not in latest]
    if failing:
        found.append("Failing: %s." % ", ".join(failing))
    if waiting:
        found.append("Never tested: %s." % ", ".join(waiting))
    return found


def check(root):
    """Return (problems, notes)."""
    docs = load(root)
    found, about = problems(docs), notes(root, docs)
    path = docs.folder / WORKBOOK
    if not path.is_file():
        return found, about + ["%s isn't built here. To open it in Excel, run: exhibit.py docs build" % WORKBOOK]
    sheets = _read_workbook(path)
    changes, conflicts = read_back(docs, sheets)
    found += conflicts
    if changes:  # a person's edits, which would be lost
        found.append("%s has changes that aren't in the text files yet (%s). Run: exhibit.py docs build"
                     % (WORKBOOK, ", ".join(changes)))
    elif not conflicts and not _up_to_date(docs, sheets):
        about.append("%s or %s is out of date. To update them, run: exhibit.py docs build" % (WORKBOOK, REPORT))
    return found, about


# --- Reading the workbook back --------------------------------------------

def _read_workbook(path):
    try:
        return xlsx.read(path.read_bytes())
    except PermissionError:
        raise DocsError("%s can't be opened. If it's open in another program, close it and try again." % path.name)
    except xlsx.WorkbookError as error:
        raise DocsError("%s: %s. Restore it from Git, or delete it and run: exhibit.py docs build" % (path.name, error))


def read_back(docs, sheets):
    """Copy changes made in the workbook into docs. Return (changes, conflicts).

    A hidden sheet records what each cell held when the workbook was built, so
    that a change made by a person can be told apart from a newer text file.
    """
    base = _base(sheets)
    if base is None:
        return [], ["%s has lost the hidden sheet that Exhibit needs to read its changes. Rename the file, run: "
                    "exhibit.py docs build, and enter the changes again." % WORKBOOK]
    changes, conflicts = [], []
    for table in (REQUIREMENTS, CASES, RESULTS):
        current = {_key(table, row): row for row in _all_rows(docs, table)}
        seen = set()
        for found in _sheet_rows(sheets, table):
            if table != RESULTS:
                found["Status"] = found["Status"] or "Active"
                found["ID"] = found["ID"] or _same_row(docs.tables[table], table, found) or next_id(docs.tables[table], table)
            key = _key(table, found)
            before = base.get((table, key))
            if key in seen:
                conflicts.append("%s appears twice on the %s sheet." % (key, table))
            elif before is None and key not in current:
                _add_row(docs, table, found, key, changes, conflicts)
            else:
                _merge_row(table, found, key, before, current.get(key), changes, conflicts)
            seen.add(key)
    return changes, conflicts


def _same_row(rows, table, found):
    """Find a new row that an earlier build saved but couldn't write back."""
    columns = [c for c in COLUMNS[table] if c not in ("ID", "Status")]
    return next((row["ID"] for row in rows if all(xlsx.clean(row[c]) == found[c] for c in columns)), None)


def _merge_row(table, found, key, before, current, changes, conflicts):
    for column, value in found.items():
        if column in KEYS[table] or column == "Recorded by":
            continue
        if column == "Result":
            value = _result(value)
        if before is not None and _hash(value) == before.get(column):
            continue  # nobody changed it here
        if current is None:
            conflicts.append("%s was changed in the workbook, but it's no longer in the text files." % key)
            return
        text = xlsx.clean(current[column]).strip()
        if value == text:
            continue  # both sides already agree
        where = "%s, %s" % (key, column)
        if before is None or _hash(text) != before.get(column):
            conflicts.append('%s is "%s" in the workbook and "%s" in the text files. Make them the same, then run the build again.'
                             % (where, _short(value), _short(text)))
        elif table == RESULTS and current["Recorded by"] == COMMAND and column != "Notes":
            conflicts.append('%s was recorded by a command, so it can\'t be edited. Change it back to "%s" and run a new round instead.'
                             % (where, _short(text)))
        elif column in CHOICES and value not in CHOICES[column]:
            conflicts.append('%s is "%s" in the workbook. Use %s.' % (where, _short(value), " or ".join(CHOICES[column])))
        else:
            current[column] = value
            changes.append(where)


def _add_row(docs, table, found, key, changes, conflicts):
    if table != RESULTS:
        docs.tables[table].append(found)
        changes.append("%s added" % key)
        return
    record = next((r for r in docs.rounds if r["round"] == found["Round"]), None)
    found["Result"] = _result(found["Result"])
    if record is None:
        conflicts.append("%s: there is no round with that name. Run: exhibit.py docs round" % key)
    elif found["Result"] not in CHOICES["Result"]:
        conflicts.append('%s has the result "%s". Use PASS, FAIL or NOT RUN.' % (key, found["Result"]))
    else:
        found["Recorded by"] = PERSON
        del found["Round"]
        record["results"].append(found)
        changes.append("%s added" % key)


class _ResultRow:
    """A result together with its round's name. Changes go to the round itself."""

    def __init__(self, name, item):
        self.name, self.item = name, item

    def __getitem__(self, column):
        return self.name if column == "Round" else self.item[column]

    def __setitem__(self, column, value):
        self.item[column] = value


def _all_rows(docs, table):
    if table != RESULTS:
        return docs.tables[table]
    return [_ResultRow(record["round"], item) for record in docs.rounds for item in record["results"]]


def _base(sheets):
    """Return {(sheet, row): {column: hash}} from the hidden sheet, or None."""
    if BASE_SHEET not in sheets:
        return None
    try:
        return {(cells[0], cells[1]): json.loads(cells[2]) for cells in sheets[BASE_SHEET][2:] if any(cells)}
    except (ValueError, IndexError):
        return None


def _sheet_rows(sheets, table):
    """Yield each row as a dict. Columns may have been moved, so use the headings."""
    columns, position = COLUMNS[table], None
    for cells in sheets.get(table, []):
        cells = [cell.strip() for cell in cells]
        if position is not None:
            row = {name: cells[i] if i < len(cells) else "" for name, i in position.items()}
            if any(row.values()):
                yield row
        elif set(columns) <= set(cells):
            position = {name: cells.index(name) for name in columns}
    if position is None:
        raise DocsError("The %s sheet in %s is missing, or its headings were changed. "
                        "Restore the workbook from Git and make the changes again." % (table, WORKBOOK))


def _key(table, row):
    return " / ".join(row[name] for name in KEYS[table])


def _hash(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:12]


def _result(value):
    value = " ".join(value.upper().split())
    return {"PASSED": "PASS", "FAILED": "FAIL", "": "NOT RUN"}.get(value, value)


def _short(text):
    return text if len(text) <= 60 else text[:57] + "..."


def set_result(root, case, result, actual, by, tested_on, notes_text="", round_name=None):
    """Record a manual result without opening the workbook. Return the round's name."""
    build(root)
    docs = load(root)
    rounds = [r for r in docs.rounds if round_name in (None, r["round"])]
    found = [(r, i) for r in rounds for i in r["results"] if i["Test case"] == case]
    if not found:
        raise DocsError("%s isn't in %s. Run: exhibit.py docs round" % (case, round_name or "any round"))
    record, item = found[-1]
    if item["Recorded by"] == COMMAND:
        raise DocsError("%s was recorded by a command in round %s, so it can't be edited. Run a new round instead."
                        % (case, record["round"]))
    item.update({"Result": result, "Actual result": actual, "Tester": by, "Tested on": tested_on})
    if notes_text:
        item["Notes"] = notes_text
    save_round(docs, record)
    build(root)
    return record["round"]


def retire(root, row_id, reason, by, today):
    """Set a test case or requirement to Retired, with why, who and when after its text. Return notes for the user."""
    if not reason.strip():
        raise DocsError("Say why %s is retired." % row_id)
    build(root)
    docs = load(root)
    table = CASES if row_id.upper().startswith(PREFIX[CASES] + "-") else REQUIREMENTS
    row = next((r for r in docs.tables[table] if r["ID"] == row_id.upper()), None)
    if row is None:
        raise DocsError("There's no %s in %s/%s." % (row_id, FOLDER, FILES[table]))
    if row["Status"] == "Retired":
        raise DocsError("%s is already retired." % row["ID"])
    text = "Test case" if table == CASES else "Requirement"
    row.update({"Status": "Retired", text: "%s (retired by %s on %s: %s)" % (row[text], by, today, reason.strip())})
    save(docs)
    build(root)
    left = [c["ID"] for c in docs.cases if c["Status"] == "Active" and linked(c) == [row["ID"]]]
    return ["%s still covers only %s. Retire it too if it no longer applies." % (c, row["ID"]) for c in left]


# --- Building -------------------------------------------------------------

def build(root):
    """Read changes back, save them and rebuild. Return (changes, rebuilt)."""
    docs = load(root)
    path, changes, sheets = docs.folder / WORKBOOK, [], None
    if path.is_file():
        sheets = _read_workbook(path)
        changes, conflicts = read_back(docs, sheets)
        if conflicts:
            raise DocsError("Nothing was changed, because:\n" + "\n".join("- " + c for c in conflicts))
        if not changes and _up_to_date(docs, sheets):
            return changes, False
    # The text files go first. If the workbook is open elsewhere and can't be
    # replaced, its changes are safe, and the next build finds both sides agree.
    save(docs)
    write_text(docs.folder / REPORT, report(docs))
    replace(path, xlsx.write(workbook_sheets(docs)))
    return changes, True


def _up_to_date(docs, sheets):
    expected = xlsx.read(xlsx.write(workbook_sheets(docs)))
    return (all(_trimmed(rows) == _trimmed(sheets.get(name, [])) for name, rows in expected.items())
            and _same_text(docs.folder / REPORT, report(docs)))


def _trimmed(rows):
    """Drop the empty cells at the end of each row, and empty rows at the end."""
    rows = [[cell.strip() for cell in row] for row in rows]
    rows = [row[:max([i + 1 for i, cell in enumerate(row) if cell] or [0])] for row in rows]
    return rows[:max([i + 1 for i, row in enumerate(rows) if row] or [0])]


def _tables(docs):
    """Return the rows of each sheet, headings first. Newest rounds come first."""
    latest = latest_results(docs)
    titles = {case["ID"]: case["Test case"] for case in docs.cases}
    requirements = [COLUMNS[REQUIREMENTS] + ["Test cases", "Current status"]]
    for row in docs.requirements:
        status, cases = requirement_status(docs, row, latest)
        requirements.append([row[c] for c in COLUMNS[REQUIREMENTS]] + [", ".join(c["ID"] for c in cases), status])
    cases = [COLUMNS[CASES] + ["Latest result", "Latest round"]]
    for row in docs.cases:
        cases.append([row[c] for c in COLUMNS[CASES]] + list(latest.get(row["ID"], ("NOT RUN", ""))))
    rounds = [["Round", "Date", "Who", "Version tested", "Scope", "Passed", "Failed", "Not run", "Outcome", "Note",
               "Code fingerprint"]]
    results = [COLUMNS[RESULTS][:2] + ["What it checks"] + COLUMNS[RESULTS][2:]]
    for record in reversed(docs.rounds):
        rounds.append([record["round"], record["date"], record["by"], record["version"], record["scope"]]
                      + list(round_counts(record)) + [round_outcome(record), record["note"], record["fingerprint"][:12]])
        for item in record["results"]:
            values = dict(item, Round=record["round"])
            values["What it checks"] = titles.get(item["Test case"], "")
            results.append([values[c] for c in results[0]])
    return requirements, cases, rounds, results


def _accepted_rows(docs):
    return [ACCEPTED_COLUMNS] + [
        [r["date"], r["by"], r["reason"], "\n".join(r["not proved"]), r["version"], r["fingerprint"][:12]]
        for r in reversed(docs.accepted)]


def workbook_sheets(docs):
    requirements, cases, rounds, results = _tables(docs)
    colours = [("PASS", "good"), ("PASSED", "good"), ("FAIL", "bad"), ("FAILED", "bad"), ("NO TESTS", "bad"),
               ("NOT RUN", "waiting"), ("PARTLY TESTED", "waiting"), ("INCOMPLETE", "waiting")]
    headings = results[0]
    recorded = headings.index("Recorded by")
    styled = [[(c, "input_header") if c in INPUTS else c for c in headings]]
    for row in results[1:]:
        styled.append([
            (value, "input") if name in INPUTS and (name == "Notes" or row[recorded] != COMMAND) else value
            for name, value in zip(headings, row)
        ])

    base = [["Sheet", "Row", "Values when built"], ["Layout", LAYOUT]]
    for table in (REQUIREMENTS, CASES, RESULTS):
        for row in _all_rows(docs, table):
            hashes = {c: _hash(xlsx.clean(row[c])) for c in COLUMNS[table] if c not in KEYS[table]}
            base.append([table, _key(table, row), json.dumps(hashes)])

    def choices(names):
        return {i: CHOICES[name] for i, name in enumerate(names) if name in CHOICES}

    sheets = [
        xlsx.Sheet("Summary", _summary_rows(docs), [24, 60, 16, 18], colours=colours),
        xlsx.Sheet(REQUIREMENTS, requirements, [10, 60, 24, 10, 18, 12, 24, 16], 1, choices(requirements[0]), colours),
        xlsx.Sheet(CASES, cases, [9, 14, 16, 42, 11, 76, 34, 10, 18, 12, 12, 30], 1, choices(cases[0]), colours),
        xlsx.Sheet("Test rounds", rounds, [32, 18, 18, 22, 12, 9, 9, 9, 13, 36, 16], 1, {}, colours),
        xlsx.Sheet(RESULTS, styled, [32, 11, 42, 12, 11, 44, 18, 14, 36], 1, choices(headings), colours),
        xlsx.Sheet(BASE_SHEET, base, hidden=True),
    ]
    if docs.accepted:
        sheets.insert(-1, xlsx.Sheet(ACCEPTED_SHEET, _accepted_rows(docs), [18, 18, 50, 60, 22, 16], 1))
    return sheets


def _facts(docs):
    latest = latest_results(docs)
    active = [(r,) + requirement_status(docs, r, latest) for r in docs.requirements if r["Status"] == "Active"]
    results = [latest.get(c["ID"], ("NOT RUN", ""))[0] for c in docs.cases if c["Status"] == "Active"]
    facts = [
        ("Requirements", "%d active, %d fully passing" % (len(active), sum(status == "PASS" for _, status, _ in active))),
        ("Test cases", "%d active: %d passing, %d failing, %d not run"
         % ((len(results),) + tuple(results.count(value) for value in CHOICES["Result"]))),
        ("Test rounds", "%d recorded" % len(docs.rounds)),
    ]
    if docs.rounds:
        last = docs.rounds[-1]
        facts.append(("Latest round", "%s, by %s, version %s: %d passed, %d failed, %d not run"
                      % ((last["date"], last["by"], last["version"] or "not recorded") + round_counts(last))))
    if docs.accepted:
        facts.append(("Accepted without full proof", "%d recorded" % len(docs.accepted)))
    return facts, active


def _summary_rows(docs):
    facts, active = _facts(docs)
    rows = [[("Test summary", "title")], []] + [[(name, "label"), value] for name, value in facts]
    rows += [[], [("Coverage", "heading")]]
    rows += [[(name, "header") for name in ("Requirement", "What it says", "Test cases", "Current status")]]
    rows += [[r["ID"], r["Requirement"], len(cases), status] for r, status, cases in active]
    rows += [[], [("How to use this workbook", "heading")]]
    rows += [[(line, "plain")] for line in (
        "Manual results: on the Round results sheet, fill in the yellow cells, then save and close the workbook.",
        "You can also edit or add requirements and test cases. Leave the ID of a new row empty.",
        "Then ask your agent to rebuild the workbook, or run: exhibit.py docs build",
        "To remove something, set its Status to Retired, or run: exhibit.py docs retire TC-001 \"why\". Deleted rows come back.",
        "Results recorded by a command can't be edited. Run a new round instead.",
        "Any app that can open and save .xlsx files will do. Keep that format when you save.",
    )]
    return rows


def report(docs):
    """The same information as Markdown, for anyone without a spreadsheet app."""
    requirements, cases, rounds, results = _tables(docs)
    facts, _ = _facts(docs)
    lines = ["# Test report", "", "<!-- Built by Exhibit. Edit the .csv files or %s instead. -->" % WORKBOOK, ""]
    lines += ["- **%s:** %s" % fact for fact in facts]
    lines += _markdown("Requirements", requirements, ["ID", "Requirement", "Test cases", "Current status"])
    lines += _markdown("Test cases", cases, ["ID", "Requirements", "Test case", "Type", "Steps or command", "Expected result", "Latest result"])
    lines += _markdown("Test rounds", rounds, ["Round", "Who", "Version tested", "Scope", "Passed", "Failed", "Not run", "Outcome"])
    if docs.rounds:
        last = docs.rounds[-1]["round"]
        lines += _markdown("Results of the latest round", [results[0]] + [r for r in results[1:] if r[0] == last],
                           ["Test case", "What it checks", "Result", "Actual result", "Tester", "Notes"])
    if docs.accepted:
        lines += _markdown("Accepted without full proof", _accepted_rows(docs), ACCEPTED_COLUMNS[:5])
    return "\n".join(lines) + "\n"


def _markdown(title, rows, columns):
    index = [rows[0].index(name) for name in columns]
    lines = ["", "## " + title, "", "| %s |" % " | ".join(columns), "|" + "---|" * len(columns)]
    for row in rows[1:]:
        cells = []
        for i, name in zip(index, columns):
            text = xlsx.clean(row[i])
            if name == "Steps or command" and row[rows[0].index("Type")] == "Automated" and "`" not in text and "\n" not in text:
                text = "`%s`" % text
            else:
                text = text.replace("&", "&amp;").replace("<", "&lt;")
            cells.append(text.replace("|", "\\|").replace("\n", "<br>"))
        lines.append("| %s |" % " | ".join(cells))
    return lines if rows[1:] else lines[:3] + ["None yet."]
