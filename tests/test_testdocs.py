import csv
import datetime
import io
import json
import subprocess
import unittest
from unittest import mock

from tests.helpers import cli, git, temp_dir, temp_repo, write

from exhibit_core import testdocs, xlsx
from exhibit_core.testdocs import CASES, COLUMNS, REQUIREMENTS, RESULTS, DocsError

ROUND = "20261213-0930-priya-shah"


def requirement(number, text="Orders have a total", **changes):
    row = {"ID": "REQ-%03d" % number, "Requirement": text, "Source": "User request", "Status": "Active",
           "Added by": "Priya Shah", "Added on": "2026-12-13"}
    return dict(row, **changes)


def case(number, linked="REQ-001", **changes):
    row = {"ID": "TC-%03d" % number, "Requirements": linked, "Area": "Orders", "Test case": "Check %d" % number,
           "Type": "Automated", "Steps or command": "python check.py", "Expected result": "exit code 0",
           "Status": "Active", "Added by": "Priya Shah", "Added on": "2026-12-13"}
    return dict(row, **changes)


def result(number, value="PASS", recorded="Command", **changes):
    row = {"Test case": "TC-%03d" % number, "Recorded by": recorded, "Result": value, "Actual result": "exit code 0",
           "Tester": "Priya Shah", "Tested on": "2026-12-13", "Notes": ""}
    if value == "NOT RUN":
        row.update({"Actual result": "", "Tester": "", "Tested on": ""})
    return dict(row, **changes)


class DocsCase(unittest.TestCase):
    """A project with two requirements, three test cases and one round."""

    def setUp(self):
        self.root = self.make_root()
        testdocs.init(self.root)
        docs = testdocs.load(self.root)
        docs.tables[REQUIREMENTS] = [requirement(1), requirement(2, "Works on a phone, \"any\" size")]
        docs.tables[CASES] = [case(1), case(2), case(3, "REQ-002, REQ-001", Type="Manual")]
        docs.rounds = [self.round(ROUND, "2026-12-13 09:30")]
        testdocs.save(docs)
        testdocs.build(self.root)
        self.folder = docs.folder
        self.workbook = docs.folder / testdocs.WORKBOOK

    def make_root(self):
        return temp_dir(self)

    def round(self, name, date, results=None):
        return {"round": name, "date": date, "by": "Priya Shah", "version": "1.0", "fingerprint": "a" * 64,
                "scope": "Full", "note": "", "results": results or [result(1), result(2), result(3, "NOT RUN", "Person")]}

    def files(self):
        return {p.name: p.read_bytes() for p in self.folder.rglob("*") if p.is_file()}

    def edit_workbook(self, change):
        """Change the workbook the way a person would, by sheet and heading."""
        sheets = xlsx.read(self.workbook.read_bytes())
        change(Editor(sheets))
        self.workbook.write_bytes(xlsx.write([xlsx.Sheet(name, rows) for name, rows in sheets.items()]))

    def edit_text(self, change):
        docs = testdocs.load(self.root)
        change(docs)
        testdocs.save(docs)


class Editor:
    def __init__(self, sheets):
        self.sheets = sheets

    def set(self, sheet, key, heading, value):
        rows = self.sheets[sheet]
        row = next(r for r in rows[1:] if key in r[:2])
        row.extend([""] * (len(rows[0]) - len(row)))
        row[rows[0].index(heading)] = value

    def add(self, sheet, values):
        self.sheets[sheet].append([values.get(heading, "") for heading in self.sheets[sheet][0]])


class InitTest(DocsCase):
    def test_running_it_again_changes_nothing(self):
        before = self.files()
        self.assertEqual(testdocs.init(self.root), [])
        self.assertEqual(self.files(), before)

    def test_the_built_files_are_left_out_of_git_without_losing_the_teams_lines(self):
        ignore = self.root / "docs" / ".gitignore"
        self.assertEqual(ignore.read_text(encoding="utf-8").splitlines()[1:], [
            "/testing/Test-Cases.xlsx", "/testing/Test-Report.md", "/architecture/Architecture.docx", "/deployment/Deployment.docx"])
        write(ignore, "drafts/\n/testing/Test-Report.md")
        self.assertTrue(testdocs.ignore_built(self.root))
        lines = ignore.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[:2], ["drafts/", "/testing/Test-Report.md"], "the team's lines stay")
        self.assertEqual(lines.count("/testing/Test-Report.md"), 1)
        self.assertEqual(lines[-3:], ["/testing/Test-Cases.xlsx", "/architecture/Architecture.docx", "/deployment/Deployment.docx"])
        self.assertFalse(testdocs.ignore_built(self.root), "then nothing more to add")

    def test_command_creates_an_empty_workbook(self):
        root = temp_dir(self)
        self.assertEqual(cli(root, "docs", "init").returncode, 0)
        names = {p.name for p in (root / "docs" / "testing").iterdir()}
        self.assertEqual(names, {".gitattributes", "requirements.csv", "test-cases.csv", "Test-Cases.xlsx", "Test-Report.md"})
        self.assertEqual(testdocs.check(root)[0], [])
        self.assertIn("already set up", cli(root, "docs", "init").stdout)

    def test_commands_explain_what_to_do_before_setup(self):
        done = cli(temp_dir(self), "docs", "check")
        self.assertEqual(done.returncode, 2)
        self.assertIn("docs init", done.stderr)
        self.assertNotIn("Traceback", done.stderr)


class BuildTest(DocsCase):
    def test_same_text_gives_the_same_workbook(self):
        before = self.workbook.read_bytes()
        self.workbook.unlink()
        testdocs.build(self.root)
        self.assertEqual(self.workbook.read_bytes(), before)

    def test_up_to_date_workbook_is_not_rewritten(self):
        before = self.workbook.stat().st_mtime_ns
        self.assertEqual(testdocs.build(self.root), ([], False))
        self.assertEqual(self.workbook.stat().st_mtime_ns, before)

    def test_new_text_is_added_to_the_workbook(self):
        self.edit_text(lambda docs: docs.requirements[0].update(Requirement="Orders have a total and a tax"))
        self.assertEqual(testdocs.build(self.root), ([], True))
        self.assertIn("Orders have a total and a tax", xlsx.read(self.workbook.read_bytes())[REQUIREMENTS][1])

    def test_sheets_and_links(self):
        sheets = xlsx.read(self.workbook.read_bytes())
        self.assertEqual(list(sheets), ["Summary", REQUIREMENTS, CASES, "Test rounds", RESULTS, "_exhibit"])
        rows = {row[0]: row[-2:] for row in sheets[REQUIREMENTS][1:]}
        self.assertEqual(rows, {"REQ-001": ["TC-001, TC-002, TC-003", "PARTLY TESTED"], "REQ-002": ["TC-003", "NOT RUN"]})
        self.assertEqual(sheets["Test rounds"][1][5:9], ["2", "0", "1", "INCOMPLETE"])

    def test_newest_round_comes_first_and_decides_the_status(self):
        self.edit_text(lambda docs: docs.rounds.append(
            self.round("20261214-0800-sam-lee", "2026-12-14 08:00", [result(1, "FAIL")])))
        testdocs.build(self.root)
        sheets = xlsx.read(self.workbook.read_bytes())
        self.assertEqual(sheets[RESULTS][1][0], "20261214-0800-sam-lee")
        self.assertEqual([row[10] for row in sheets[CASES][1:]], ["FAIL", "PASS", "NOT RUN"])
        self.assertEqual(sheets[REQUIREMENTS][1][-1], "FAIL")


class ReadBackTest(DocsCase):
    def test_manual_result(self):
        def fill_in(book):
            for heading, value in (("Result", "passed"), ("Actual result", "Fits"), ("Tester", "Sam Lee"), ("Tested on", "2026-12-14")):
                book.set(RESULTS, "TC-003", heading, value)
        self.edit_workbook(fill_in)
        changes, rebuilt = testdocs.build(self.root)
        self.assertEqual((len(changes), rebuilt), (4, True))
        item = testdocs.load(self.root).rounds[0]["results"][2]
        self.assertEqual((item["Result"], item["Actual result"], item["Tester"]), ("PASS", "Fits", "Sam Lee"))
        self.assertEqual(testdocs.build(self.root), ([], False))

    def test_edited_and_added_rows(self):
        def change(book):
            book.set(REQUIREMENTS, "REQ-001", "Requirement", "Orders have a total\nin euros")
            book.add(CASES, {"Requirements": "REQ-002", "Test case": "Added by hand", "Type": "Manual",
                             "Steps or command": "Look", "Expected result": "Fits", "Added by": "Sam Lee", "Added on": "2026-12-14"})
        self.edit_workbook(change)
        testdocs.build(self.root)
        docs = testdocs.load(self.root)
        self.assertEqual(docs.requirements[0]["Requirement"], "Orders have a total\nin euros")
        self.assertEqual((docs.cases[3]["ID"], docs.cases[3]["Status"], docs.cases[3]["Test case"]), ("TC-004", "Active", "Added by hand"))
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_order_of_rows_and_columns_does_not_matter(self):
        def shuffle(book):
            book.set(REQUIREMENTS, "REQ-002", "Requirement", "Changed")
            rows = book.sheets[REQUIREMENTS]
            rows[1:] = reversed(rows[1:])
            book.sheets[REQUIREMENTS] = [list(reversed(row)) for row in rows]
        self.edit_workbook(shuffle)
        self.assertEqual(testdocs.build(self.root)[0], ["REQ-002, Requirement"])

    def test_text_wins_when_only_the_text_changed(self):
        self.edit_text(lambda docs: docs.cases[0].update({"Test case": "New text"}))
        self.edit_workbook(lambda book: book.set(CASES, "TC-002", "Area", "New area"))
        testdocs.build(self.root)
        docs = testdocs.load(self.root)
        self.assertEqual((docs.cases[0]["Test case"], docs.cases[1]["Area"]), ("New text", "New area"))

    def assertStops(self, *parts):
        before = self.files()
        with self.assertRaises(DocsError) as stopped:
            testdocs.build(self.root)
        for part in parts:
            self.assertIn(part, str(stopped.exception))
        self.assertEqual(self.files(), before, "nothing may be written")

    def test_stops_when_both_sides_changed(self):
        self.edit_text(lambda docs: docs.cases[0].update(Area="From text"))
        self.edit_workbook(lambda book: (book.set(CASES, "TC-001", "Area", "From workbook"), book.set(CASES, "TC-002", "Area", "Fine")))
        self.assertStops("TC-001, Area", "From text", "From workbook")

    def test_stops_when_a_command_result_was_edited(self):
        self.edit_workbook(lambda book: book.set(RESULTS, "TC-001", "Result", "FAIL"))
        self.assertStops("TC-001, Result was recorded by a command")

    def test_notes_on_a_command_result_are_allowed(self):
        self.edit_workbook(lambda book: book.set(RESULTS, "TC-001", "Notes", "Slow today"))
        testdocs.build(self.root)
        self.assertEqual(testdocs.load(self.root).rounds[0]["results"][0]["Notes"], "Slow today")

    def test_stops_on_a_made_up_result(self):
        self.edit_workbook(lambda book: book.set(RESULTS, "TC-003", "Result", "mostly"))
        self.assertStops("MOSTLY", "PASS or FAIL or NOT RUN")

    def test_stops_when_the_hidden_sheet_is_gone(self):
        self.edit_workbook(lambda book: book.sheets.pop("_exhibit"))
        self.assertStops("hidden sheet")

    def test_stops_when_the_file_is_not_a_workbook(self):
        write(self.workbook, "<<<<<<< HEAD")
        self.assertStops("can't be read")

    def test_nothing_is_lost_if_the_workbook_is_open_during_a_build(self):
        def change(book):
            book.set(RESULTS, "TC-003", "Result", "FAIL")
            book.set(RESULTS, "TC-003", "Tester", "Sam Lee")
            book.add(REQUIREMENTS, {"Requirement": "New", "Added by": "Sam Lee", "Added on": "2026-12-14"})
        self.edit_workbook(change)
        replace = testdocs.replace

        def locked(path, data):
            if path.name == testdocs.WORKBOOK:
                raise DocsError("locked")
            replace(path, data)
        with mock.patch.object(testdocs, "replace", locked):
            self.assertRaises(DocsError, testdocs.build, self.root)
        self.assertEqual(testdocs.build(self.root), ([], True))
        docs = testdocs.load(self.root)
        self.assertEqual([row["ID"] for row in docs.requirements], ["REQ-001", "REQ-002", "REQ-003"])
        self.assertEqual(docs.rounds[0]["results"][2]["Result"], "FAIL")


class CheckTest(DocsCase):
    def found(self):
        return "\n".join(testdocs.check(self.root)[0])

    def test_clean_project(self):
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_text_problems(self):
        def spoil(docs):
            docs.requirements.append(requirement(3))
            docs.requirements.append(requirement(2))
            docs.cases.append(case(4, "REQ-009"))
            docs.cases.append(case(5, **{"Steps or command": "", "Status": "Deleted"}))
            docs.cases.append(case(6, ID="T6"))
            docs.rounds[0]["results"].append(result(99))
            docs.rounds[0]["results"][0]["Tester"] = ""
        self.edit_text(spoil)
        testdocs.build(self.root)
        found = self.found()
        for text in (
            "REQ-003 has no active test case", "REQ-002 is used twice in requirements.csv. Give the newer row the ID REQ-004",
            "TC-004 points to REQ-009", 'TC-005 has no "Steps or command"', 'TC-005 has the status "Deleted"',
            "IDs look like TC-001", "TC-099 in round %s isn't in test-cases.csv" % ROUND, "doesn't say who tested it",
        ):
            self.assertIn(text, found)

    def test_out_of_date_files(self):
        self.edit_text(lambda docs: docs.cases[0].update(Area="New"))
        self.assertEqual(self.found(), "", "built files aren't kept in Git, so an old one is only a note")
        self.assertIn("out of date", "\n".join(testdocs.check(self.root)[1]))
        testdocs.build(self.root)
        self.edit_workbook(lambda book: book.set(CASES, "TC-001", "Area", "Newer"))
        self.assertIn("aren't in the text files yet (TC-001, Area)", self.found())
        testdocs.build(self.root)
        write(self.folder / testdocs.REPORT, "old")
        self.assertIn("out of date", "\n".join(testdocs.check(self.root)[1]))
        self.workbook.unlink()
        self.assertEqual(self.found(), "")
        self.assertIn("Test-Cases.xlsx isn't built here", "\n".join(testdocs.check(self.root)[1]))

    def test_notes(self):
        text = "\n".join(testdocs.check(self.root)[1])
        self.assertIn("The code has changed since the latest round", text)
        self.assertIn("Never tested: TC-003", text)

    def test_broken_csv_names_the_line(self):
        path = self.folder / "requirements.csv"
        write(path, path.read_text(encoding="utf-8") + "REQ-003,Total, with tax,User,Active,Priya Shah,2026-12-13\n")
        with self.assertRaises(DocsError) as stopped:
            testdocs.load(self.root)
        self.assertIn("requirements.csv, line 4 has 7 values instead of 6", str(stopped.exception))


class NoSpreadsheetAppTest(DocsCase):
    def test_report_has_the_same_information(self):
        text = (self.folder / testdocs.REPORT).read_text(encoding="utf-8")
        for part in ("- **Test cases:** 3 active: 2 passing, 0 failing, 1 not run",
                     "| REQ-001 | Orders have a total | TC-001, TC-002, TC-003 | PARTLY TESTED |",
                     "| `python check.py` |", "## Results of the latest round", "| TC-003 | Check 3 | NOT RUN |"):
            self.assertIn(part, text)

    def test_report_keeps_tables_intact(self):
        self.edit_text(lambda docs: docs.requirements[0].update(Requirement="a | b\n<b>c</b>"))
        testdocs.build(self.root)
        self.assertIn("| a \\| b<br>&lt;b>c&lt;/b> |", (self.folder / testdocs.REPORT).read_text(encoding="utf-8"))

    def test_manual_result_by_command(self):
        done = cli(self.root, "docs", "result", "TC-003", "pass", "--actual", "Fits on a phone", "--by", "Sam Lee")
        self.assertEqual(done.returncode, 0, done.stderr)
        item = testdocs.load(self.root).rounds[0]["results"][2]
        self.assertEqual((item["Result"], item["Actual result"], item["Tester"]), ("PASS", "Fits on a phone", "Sam Lee"))
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_command_results_cannot_be_replaced(self):
        done = cli(self.root, "docs", "result", "TC-001", "fail", "--actual", "x", "--by", "Sam Lee")
        self.assertEqual(done.returncode, 2)
        self.assertIn("recorded by a command", done.stderr)


class RetireTest(DocsCase):
    def test_a_case_is_retired_with_why_who_and_when(self):
        done = cli(self.root, "docs", "retire", "tc-002", "Replaced by TC-001", "--by", "Sam Lee")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("TC-002 is retired.", done.stdout)
        row = testdocs.load(self.root).cases[1]
        today = datetime.date.today().isoformat()
        self.assertEqual((row["Status"], row["Test case"]),
                         ("Retired", "Check 2 (retired by Sam Lee on %s: Replaced by TC-001)" % today))
        cells = [cell for row in xlsx.read(self.workbook.read_bytes())[CASES] for cell in row]
        self.assertIn("Retired", cells, "the workbook is rebuilt with it")
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_a_requirement_names_the_cases_left_on_it(self):
        done = cli(self.root, "docs", "retire", "REQ-002", "Phones are out of scope", "--by", "Sam Lee")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(testdocs.load(self.root).requirements[1]["Status"], "Retired")
        self.assertNotIn("TC-003", done.stdout, "it also covers REQ-001")
        docs = testdocs.load(self.root)
        docs.cases[1]["Requirements"] = "REQ-002"
        docs.requirements[1]["Status"] = "Active"
        testdocs.save(docs)
        testdocs.build(self.root)
        done = cli(self.root, "docs", "retire", "REQ-002", "Out of scope", "--by", "Sam Lee")
        self.assertIn("Note: TC-002 still covers only REQ-002. Retire it too if it no longer applies.", done.stdout)

    def test_mistakes_change_nothing(self):
        cli(self.root, "docs", "retire", "TC-001", "Old", "--by", "Sam Lee")
        before = self.files()
        for args, said in ((("TC-009", "x"), "There's no TC-009 in docs/testing/test-cases.csv."),
                           (("TC-001", "x"), "TC-001 is already retired."), (("TC-002", "  "), "Say why TC-002 is retired.")):
            done = cli(self.root, "docs", "retire", *args)
            self.assertEqual(done.returncode, 2, done.stdout)
            self.assertIn(said, done.stderr)
        self.assertEqual(self.files(), before)


class MergeTest(DocsCase):
    def make_root(self):
        return temp_repo(self)

    def test_two_branches(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "docs")
        git(self.root, "branch", "-M", "one")
        git(self.root, "branch", "two")
        for branch, number, name in (("one", 4, "20261214-0900-priya-shah"), ("two", 5, "20261214-0900-sam-lee")):
            git(self.root, "checkout", "-q", branch)
            self.edit_text(lambda docs: (
                docs.cases.append(case(number)),
                docs.rounds.append(self.round(name, "2026-12-14 09:00", [result(number)]))))
            testdocs.build(self.root)
            git(self.root, "add", "-A")
            git(self.root, "commit", "-qm", branch)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "merge", "-q", "one"],
                       cwd=str(self.root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        conflicts = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=U"], cwd=str(self.root)).decode().split()
        self.assertEqual(conflicts, [], "the built files aren't in Git, and the text files merge")
        testdocs.build(self.root)
        docs = testdocs.load(self.root)
        self.assertEqual(sorted(row["ID"] for row in docs.cases), ["TC-%03d" % n for n in range(1, 6)])
        self.assertEqual(len(docs.rounds), 3)
        self.assertEqual(testdocs.check(self.root)[0], [])


class FormatTest(DocsCase):
    def test_csv_round_trip(self):
        self.edit_text(lambda docs: docs.requirements[0].update(Requirement='Comma, "quote"\nand line'))
        self.assertEqual(testdocs.load(self.root).requirements[0]["Requirement"], 'Comma, "quote"\nand line')
        rows = list(csv.reader(io.StringIO((self.folder / "requirements.csv").read_text(encoding="utf-8"))))
        self.assertEqual(rows[0], COLUMNS[REQUIREMENTS])

    def test_windows_line_endings_do_not_matter(self):
        for path in list(self.folder.glob("*.csv")) + [self.folder / testdocs.REPORT] + list(self.folder.glob("rounds/*/*.json")):
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(testdocs.check(self.root)[0], [])
        self.assertEqual(testdocs.build(self.root), ([], False))

    def test_round_file_must_match_its_name(self):
        record = json.loads((self.folder / "rounds" / "priya-shah" / (ROUND + ".json")).read_text(encoding="utf-8"))
        write(self.folder / "rounds" / "other.json", json.dumps(record))
        self.assertRaises(DocsError, testdocs.load, self.root)


if __name__ == "__main__":
    unittest.main()
