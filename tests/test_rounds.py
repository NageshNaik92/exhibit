import json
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


KEY = "AKIA" + "ABCDEFGHIJKLMNOP"  # built here, so the repo holds no key-shaped text


class MaskTest(RoundCase):
    """A round's result is shared through Git, so secrets in the output are masked, in it and in the log."""

    def test_secrets_and_the_teams_patterns_are_masked(self):
        write(self.root / "exhibit.yml", "mask:\n  - cust-[0-9]+\n")
        write(self.root / "leaks.py", "print('key %s for cust-123')\n" % KEY)
        self.use(self.command(1, "python leaks.py"))
        record = rounds.run_round(self.root)
        self.assertEqual(record["results"][0]["Actual result"], "exit code 0 · key [masked] for [masked]")
        logs = list((self.root / ".evidence" / "rounds").rglob("*.log"))
        self.assertTrue(logs)
        for log in logs:
            text = log.read_text(encoding="utf-8")
            self.assertNotIn(KEY, text)
            self.assertNotIn("cust-123", text)
        shared = "".join(p.read_text(encoding="utf-8") for p in (self.root / "docs" / "testing").rglob("*.json"))
        self.assertNotIn(KEY, shared)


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

    def test_each_person_keeps_their_newest_rounds_in_their_own_folder(self):
        self.use(self.command(1, "python passes.py"))
        write(self.root / "exhibit.yml", "rounds:\n  keep: 2\n")
        old = self.root / "docs" / "testing" / "rounds"
        record = {"round": "20261201-0900-sam-lee", "date": "2026-12-01 09:00", "by": "Sam Lee", "version": "", "fingerprint": "",
                  "scope": "Full", "note": "", "results": []}
        write(old / "20261201-0900-sam-lee.json", json.dumps(record))  # someone else's, in the old flat folder
        names = [rounds.run_round(self.root, note=str(n))["round"] for n in range(3)]
        mine = sorted(p.stem for p in (old / "zoe-o-brien").glob("*.json"))
        self.assertEqual(mine, sorted(names[1:]), "only the newest 2 of mine")
        self.assertTrue((old / "20261201-0900-sam-lee.json").is_file(), "nobody else's rounds are touched")
        self.assertEqual([r["round"] for r in testdocs.load(self.root).rounds], ["20261201-0900-sam-lee"] + names[1:])
        self.assertEqual(testdocs.check(self.root)[0], [])

    def test_keep_0_keeps_every_round(self):
        self.use(self.command(1, "python passes.py"))
        write(self.root / "exhibit.yml", "rounds:\n  keep: 0\n")
        for n in range(7):
            rounds.run_round(self.root, note=str(n))
        self.assertEqual(len(list((self.root / "docs" / "testing" / "rounds" / "zoe-o-brien").glob("*.json"))), 7)

    def test_an_old_round_stays_while_it_holds_a_cases_latest_result(self):
        self.use(self.command(1, "python passes.py"), self.command(2, "Open the page", Type="Manual"))
        write(self.root / "exhibit.yml", "rounds:\n  keep: 1\n")
        first = rounds.run_round(self.root)["round"]
        testdocs.set_result(self.root, "TC-002", "PASS", "it opens", "Sam Lee", "2026-12-21", round_name=first)
        later = [rounds.run_round(self.root, note=str(n))["round"] for n in range(2)]
        names = [r["round"] for r in testdocs.load(self.root).rounds]
        self.assertEqual(names, [first, later[-1]], "the hand check's round stays; the plain middle one goes")

    def test_five_are_kept_by_default(self):
        self.use(self.command(1, "python passes.py"))
        for n in range(7):
            rounds.run_round(self.root, note=str(n))
        self.assertEqual(len(testdocs.load(self.root).rounds), 5)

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


class FasterTest(RoundCase):
    """Commands run some at a time, and a round leaves out what passed when nothing has changed since."""

    def ledger(self):
        import datetime
        from exhibit_core import ledger
        ledger.append(self.root / ".evidence" / ".ledger" / "s1.jsonl", {
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "tool": "Bash", "command": "ls",
            "changes_files": False})

    def test_commands_run_at_once_and_results_stay_in_case_order(self):
        write(self.root / "slow.py", "import time\ntime.sleep(3)\nprint('slow')\n")
        write(self.root / "exhibit.yml", "rounds:\n  parallel: 4\n")
        self.use(*[self.command(n, "python slow.py %d" % n) for n in range(1, 5)])
        started = time.time()
        record = rounds.run_round(self.root)
        self.assertLess(time.time() - started, 10, "four 3 second commands ran one after another (12 s)")
        self.assertEqual([r["Test case"] for r in record["results"]], ["TC-001", "TC-002", "TC-003", "TC-004"])
        self.assertEqual({r["Result"] for r in record["results"]}, {"PASS"})

    def test_a_failure_is_run_again_alone_and_that_result_is_kept(self):
        # Fails while another copy is running, as tests that share a file can.
        write(self.root / "shy.py", "import os, sys, time\nopen('busy-%s' % sys.argv[1], 'w').close()\ntime.sleep(1)\n"
              "others = [n for n in os.listdir('.') if n.startswith('busy-') and n != 'busy-' + sys.argv[1]]\n"
              "time.sleep(0.5)\nos.remove('busy-' + sys.argv[1])\nsys.exit(1 if others else 0)\n")
        write(self.root / ".gitignore", "ignored.txt\nbusy-*\n")
        self.use(self.command(1, "python shy.py 1"), self.command(2, "python shy.py 2"), self.command(3, "python fails.py"))
        results = [r["Result"] for r in rounds.run_round(self.root)["results"]]
        self.assertEqual(results, ["PASS", "PASS", "FAIL"])

    def test_one_at_a_time(self):
        write(self.root / "exhibit.yml", "rounds:\n  parallel: 1\n")
        write(self.root / "slow.py", "import time\ntime.sleep(1)\n")
        self.use(self.command(1, "python slow.py 1"), self.command(2, "python slow.py 2"))
        started = time.time()
        rounds.run_round(self.root)
        self.assertGreaterEqual(time.time() - started, 2)

    def test_nothing_changed_so_passed_commands_dont_run_again(self):
        self.ledger()
        self.use(self.command(1, "python passes.py"), self.command(2, "python fails.py"))
        first = rounds.run_round(self.root)
        second = rounds.run_round(self.root)
        self.assertEqual([r["Test case"] for r in second["results"]], ["TC-002"], "the failure runs again")
        self.assertEqual(second["scope"], "Selected")
        self.assertIn("only what %s didn't run" % first["round"], second["note"])
        write(self.root / "fails.py", "print('fixed')\n")
        self.assertEqual(len(rounds.run_round(self.root)["results"]), 2, "a change runs everything")
        third = rounds.run_round(self.root)
        self.assertIsNone(third["round"])
        self.assertEqual(len(testdocs.load(self.root).rounds), 3, "no round is recorded when nothing ran")
        self.assertEqual(len(rounds.run_round(self.root, again=True)["results"]), 2)

    def test_a_new_case_runs_on_its_own(self):
        self.ledger()
        self.use(self.command(1, "python passes.py"))
        rounds.run_round(self.root)
        self.use(self.command(1, "python passes.py"), self.command(2, "python passes.py --twice"))
        # test-cases.csv changed, which a test could read, so everything runs again
        self.assertEqual(len(rounds.run_round(self.root)["results"]), 2)
        self.assertIsNone(rounds.run_round(self.root)["round"])

    def test_always_runs_without_a_ledger_or_after_an_edit(self):
        self.use(self.command(1, "python passes.py"))
        rounds.run_round(self.root)
        self.assertIsNotNone(rounds.run_round(self.root)["round"], "no ledger, so nothing says what ran")
        self.ledger()
        rounds.run_round(self.root)
        from exhibit_core import ledger
        import datetime
        ledger.append(self.root / ".evidence" / ".ledger" / "s1.jsonl", {
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "tool": "Edit", "file_path": "app.py",
            "changes_files": True})
        self.assertIsNotNone(rounds.run_round(self.root)["round"])

    def test_command_line_says_the_round_wasnt_run(self):
        self.ledger()
        self.use(self.command(1, "python passes.py"))
        cli(self.root, "docs", "round")
        done = cli(self.root, "docs", "round")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Round not run again: nothing has changed since round", done.stdout)
        self.assertIn("1 passed", cli(self.root, "docs", "round", "--again").stdout)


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
