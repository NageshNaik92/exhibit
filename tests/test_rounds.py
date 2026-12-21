import os
import time
import unittest
from pathlib import Path

from tests.helpers import cli, git, temp_repo, write

from exhibit_core import rounds, testdocs
from exhibit_core.testdocs import CASES, REQUIREMENTS, DocsError
from tests.test_testdocs import case, requirement


class RoundCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        git(self.root, "config", "user.name", "Zoë O'Brien")
        write(self.root / "passes.py", "print('all good')\n")
        write(self.root / "fails.py", "import sys\nprint('2 duplicates')\nsys.exit(3)\n")
        testdocs.init(self.root)

    def use(self, *cases):
        docs = testdocs.load(self.root)
        docs.tables[REQUIREMENTS] = [requirement(1)]
        docs.tables[CASES] = list(cases)
        testdocs.save(docs)

    def command(self, number, text, **changes):
        return case(number, **dict({"Steps or command": text}, **changes))


class RunTest(RoundCase):
    def test_records_what_really_happened(self):
        self.use(
            self.command(1, "python passes.py"), self.command(2, "python fails.py"),
            self.command(3, "no-such-tool-x --version"), self.command(4, "Open the page", Type="Manual"),
            self.command(5, "python passes.py", Status="Retired"),
        )
        record = rounds.run_round(self.root)
        found = [(r["Test case"], r["Recorded by"], r["Result"], r["Actual result"]) for r in record["results"]]
        self.assertEqual(found, [
            ("TC-001", "Command", "PASS", "exit code 0 · all good"),
            ("TC-002", "Command", "FAIL", "exit code 3 · 2 duplicates"),
            ("TC-003", "Command", "NOT RUN", "no-such-tool-x isn't installed on this computer"),
            ("TC-004", "Person", "NOT RUN", ""),
        ])
        self.assertEqual(record["by"], "Zoë O'Brien")
        self.assertRegex(record["round"], r"\A\d{8}-\d{4}-zoe-o-brien\Z")
        self.assertEqual(testdocs.load(self.root).rounds, [record])
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_code_is_current_after_the_round_and_after_committing_it(self):
        self.use(self.command(1, "python passes.py"))
        rounds.run_round(self.root)
        self.assertEqual(testdocs.check(self.root), ([], []))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "round")
        self.assertEqual(testdocs.check(self.root), ([], []))
        write(self.root / "app.py", "print(2)\n")
        self.assertIn("The code has changed", testdocs.check(self.root)[1][0])

    def test_rounds_in_the_same_minute_get_different_names(self):
        self.use(self.command(1, "python passes.py"))
        names = {rounds.run_round(self.root, note=str(n))["round"] for n in range(2)}
        self.assertEqual(len(names), 2)

    def test_a_later_round_in_the_same_minute_wins(self):
        self.use(self.command(1, "python fails.py"))
        first = rounds.run_round(self.root)
        write(self.root / "fails.py", "print('fixed')\n")
        second = rounds.run_round(self.root)
        self.assertTrue(second["round"] == first["round"] + "-2" or second["date"] > first["date"])
        self.assertEqual(testdocs.load(self.root).rounds[-1]["round"], second["round"])
        self.assertNotIn("Failing: TC-001.", testdocs.check(self.root)[1])

    def test_chosen_cases(self):
        self.use(self.command(1, "python passes.py"), self.command(2, "python fails.py"))
        record = rounds.run_round(self.root, only=["TC-001"])
        self.assertEqual((record["scope"], len(record["results"])), ("Selected", 1))
        self.assertRaises(DocsError, rounds.run_round, self.root, ["TC-009"])

    def test_notes_files_that_changed_during_the_round(self):
        self.use(self.command(1, "python touch.py"))
        write(self.root / "touch.py", "open('made.txt', 'w').close()\n")
        self.assertIn("files changed", rounds.run_round(self.root)["note"])

    def test_raw_output_is_not_shared_through_git(self):
        self.use(self.command(1, "python passes.py"))
        name = rounds.run_round(self.root)["round"]
        self.assertTrue((self.root / ".evidence" / "rounds" / name / "TC-001.log").is_file())
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "round")
        self.assertNotIn("TC-001.log", rounds.git_output(self.root, "ls-files"))

    def test_does_not_start_with_broken_documents(self):
        self.use(self.command(1, "python touch.py", Requirements="REQ-005"))
        write(self.root / "touch.py", "open('made.txt', 'w').close()\n")
        self.assertRaises(DocsError, rounds.run_round, self.root)
        self.assertFalse((self.root / "made.txt").exists())


class CommandTest(RoundCase):
    def run_command(self, command, **options):
        return rounds.run_command(self.root, command, self.root / "out.log", **options)

    def test_timeout_stops_everything_the_command_started(self):
        write(self.root / "child.py", "import time\ntime.sleep(3)\nopen('late.txt', 'w').close()\n")
        write(self.root / "slow.py", "import subprocess, sys\nsubprocess.run([sys.executable, 'child.py'])\n")
        started = time.time()
        self.assertEqual(self.run_command("python slow.py", timeout=1), ("FAIL", "stopped after 1 seconds"))
        self.assertLess(time.time() - started, 3)
        time.sleep(3.5)
        self.assertFalse((self.root / "late.txt").exists())

    def test_private_paths_are_shortened(self):
        write(self.root / "where.py", "import os, pathlib\nprint(os.getcwd())\nprint(pathlib.Path.home())\n")
        text = self.run_command("python where.py")[1]
        self.assertNotIn(str(Path.home()), text)
        self.assertNotIn(os.path.basename(str(self.root)), text)

    def test_missing_script_is_not_run(self):
        self.assertEqual(self.run_command("./missing/tool")[0], "NOT RUN")

    def test_failing_shell_command_is_a_failure(self):
        self.assertEqual(self.run_command("cd no-such-folder")[0], "FAIL")


class CliTest(RoundCase):
    def test_exit_code_and_totals(self):
        self.use(self.command(1, "python passes.py"))
        done = cli(self.root, "docs", "round", "--app-version", "1.2.0", "--note", "before release")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("1 passed, 0 failed, 0 not run", done.stdout)
        record = testdocs.load(self.root).rounds[0]
        self.assertEqual((record["version"], record["note"]), ("1.2.0", "before release"))
        self.use(self.command(1, "python fails.py"))
        self.assertEqual(cli(self.root, "docs", "round").returncode, 1)

    def test_dry_run_runs_nothing(self):
        self.use(self.command(1, "python fails.py"))
        done = cli(self.root, "docs", "round", "--dry-run")
        self.assertEqual(done.returncode, 0)
        self.assertIn("TC-001  Automated: python fails.py", done.stdout)
        self.assertEqual(testdocs.load(self.root).rounds, [])


if __name__ == "__main__":
    unittest.main()
