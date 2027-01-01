import datetime
import json
import os
import re
import sys
import time
import unittest
import unittest.mock

from tests.helpers import cli, git, temp_repo, write

from exhibit_core import gate, ledger, safety, tasks, testdocs
from exhibit_core.fingerprint import fingerprint

NOW = datetime.datetime(2026, 12, 17, 9, 30, tzinfo=datetime.timezone.utc)
PY = '"%s"' % sys.executable


class StartTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        git(self.root, "config", "user.name", "Priya Shah")

    def test_one_command_gives_what_step_one_needs(self):
        task, text = tasks.start(self.root, "Add item total", now=NOW)
        self.assertEqual(task.name, "20261217-0930-priya-shah-add-item-total")
        self.assertTrue((task / "logs").is_dir() and (task / "q").is_dir())
        self.assertIn("Task folder: .evidence/20261217-0930-priya-shah-add-item-total/", text)
        self.assertIn("By: Priya Shah", text)
        self.assertIn("Team settings: none (no exhibit.yml)", text)
        self.assertIn("# Criteria — Add item total\nCreated: 2026-12-17T09:30:00+00:00\nBy: Priya Shah", text)
        self.assertIn("Set up: .evidence/.gitignore, docs/", text)
        self.assertFalse((task / "CRITERIA.md").exists(), "the agent writes the criteria")

    def test_nothing_else_is_created_and_a_second_task_gets_its_own_folder(self):
        tasks.start(self.root, "One", now=NOW)
        before = fingerprint(self.root)
        second, text = tasks.start(self.root, "One", now=NOW)
        self.assertEqual(second.name, "20261217-0930-priya-shah-one-2")
        self.assertNotIn("Set up:", text)
        self.assertEqual(fingerprint(self.root), before)

    def test_name_given_in_chat_and_unknown(self):
        task, text = tasks.start(self.root, "x", by="Sam Lee (from chat)", now=NOW)
        self.assertEqual(task.name, "20261217-0930-sam-lee-x")
        self.assertIn("By: Sam Lee (from chat)", text)
        self.assertEqual(tasks.start(self.root, "y", by="unknown", now=NOW)[0].name, "20261217-0930-y")

    def test_team_rules_are_spelled_out(self):
        write(self.root / "exhibit.yml", "version: 1\ndata:\n  runner: dbt\n  keys:\n    fct_orders: order_id\n  reconcile:\n"
              "    - model: fct_orders\n      against: stg_orders\n      key: order_id\n      tolerance: 0\n"
              "  never_done_if:\n    - nulls_in: [customer_id]\ncode:\n  test_cmd: pytest -q\n")
        rules = "\n".join(tasks.team_rules(self.root))
        for wanted in ("Team settings from exhibit.yml", "Run queries with dbt.", "fct_orders: the key is order_id.",
                       "Reconcile fct_orders with stg_orders on order_id, both ways; up to 0 keys",
                       "Never done while this fails, as its own criterion:", "Test with: `pytest -q`"):
            self.assertIn(wanted, rules)
        write(self.root / "exhibit.yml", "gate:\n  mode: sometimes\n")
        self.assertIn("has a problem, so the defaults apply", tasks.team_rules(self.root)[0])

    def test_command_line(self):
        done = cli(self.root, "start", "Fix", "the", "total")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("-priya-shah-fix-the-total/", done.stdout)


class RunTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "x", by="T", now=NOW)

    def test_output_and_exit_code_are_saved_and_shown(self):
        text, code = tasks.run_check(self.root, "Keys", PY + ' -c "print(1204); raise SystemExit(3)"')
        self.assertEqual(code, 3)
        self.assertIn("1204\nexit code: 3\nSaved: logs/01-keys.log", text)
        saved = (self.task / "logs" / "01-keys.log").read_text(encoding="utf-8")
        self.assertTrue(saved.endswith("1204\nexit code: 3\n"), saved)
        self.assertEqual(tasks.run_check(self.root, "keys", PY + ' -c "print(2)"')[0].splitlines()[-1], "Saved: logs/02-keys.log")

    def test_long_output_is_cut_on_screen_but_kept_in_the_file(self):
        text, _ = tasks.run_check(self.root, "many", PY + ' -c "print(*range(100), sep=chr(10))"')
        self.assertIn("... 60 lines before these are in the file", text)
        self.assertEqual(len(text.splitlines()), 43)
        self.assertIn("\n0\n1\n", (self.task / "logs" / "01-many.log").read_text(encoding="utf-8"))

    def test_destructive_commands_are_refused(self):
        for command in ("rm -rf build", 'duckdb dev.duckdb -c "DELETE FROM orders"', "git push --force", "dbt build --full-refresh"):
            with self.subTest(command=command):
                text, code = tasks.run_check(self.root, "x", command)
                self.assertEqual(code, 3)
                self.assertIn("Checks must only read", text)
        self.assertEqual(list((self.task / "logs").iterdir()), [])

    def test_command_line(self):
        done = cli(self.root, "run", "hello", "--", sys.executable, "-c", "print('hi there')")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("hi there\nexit code: 0\nSaved: logs/01-hello.log", done.stdout)
        self.assertEqual(cli(self.root, "run", "x", "--", "rm", "-rf", "app.py").returncode, 3)
        self.assertTrue((self.root / "app.py").exists())


class DocumentsOffTest(unittest.TestCase):
    """documents: false in exhibit.yml: nothing in docs/ is made, updated or checked."""
    OK = PY + ' -c "print(42)"'

    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / "exhibit.yml", "documents: false\n")

    def test_start_init_and_verify_leave_docs_alone(self):
        from exhibit_core import init
        task, text = tasks.start(self.root, "Totals", by="Priya Shah")
        self.assertIn("- The project documents are off: add and update nothing in docs/", text)
        self.assertIn("documents: false), so none were created.", "\n".join(init.init(self.root)))
        write(task / "CRITERIA.md", "# Criteria — Totals\nBy: Priya Shah\nRequest: Add the total\n\n"
              "1. [keep] The total is right\n   test: %s\n\nBaselines: none\n" % self.OK)
        done = cli(self.root, "verify")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("VERDICT: DONE", done.stdout)
        for line in ("Added REQ", "Added TC", "Documents updated", "Test round"):
            self.assertNotIn(line, done.stdout)
        self.assertFalse((self.root / "docs").exists())

    def test_the_gate_and_prepush_ignore_documents_left_from_before(self):
        from exhibit_core import githooks
        write(self.root / "exhibit.yml", "")
        task, _ = tasks.start(self.root, "Totals", by="Priya Shah")
        docs = testdocs.load(self.root)
        docs.cases.append({"ID": "TC-001", "Requirements": "REQ-009", "Area": "x", "Test case": "x", "Type": "Automated",
                           "Steps or command": PY + ' -c "raise SystemExit(1)"', "Expected result": "exit code 0",
                           "Status": "Active", "Added by": "P", "Added on": "2027-01-01"})
        testdocs.save(docs)
        self.assertTrue(gate._document_problems(self.root), "on: REQ-009 doesn't exist")
        write(self.root / "exhibit.yml", "documents: false\n")
        self.assertEqual(gate._document_problems(self.root), [])
        self.assertEqual(cli(self.root, "run", "--task", str(task), "answer", "--", self.OK).returncode, 0)
        lines, code = githooks.prepush(self.root, timeout=60)
        self.assertEqual(code, 0, lines)
        self.assertIn("newest task's checks", lines[0])

    def test_on_by_default_and_only_true_or_false(self):
        from exhibit_core import config
        write(self.root / "exhibit.yml", "")
        tasks.start(self.root, "Totals", by="Priya Shah")
        self.assertTrue((self.root / "docs" / "testing" / "test-cases.csv").is_file())
        write(self.root / "exhibit.yml", "documents: no\n")
        values, problem = config.settings(self.root)
        self.assertIn("documents must be true or false", problem)
        self.assertIs(values["documents"], True, "a bad file leaves the defaults")


class ReadsReuseTest(unittest.TestCase):
    """A passed check that says which files it reads isn't run again while none of them has changed."""
    COUNT = PY + ' -c "import pathlib; print(len(pathlib.Path(\'app.py\').read_text()))"'

    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / "README.md", "# x\n")
        write(self.root / "src" / "lib.py", "x = 1\n")
        self.task, _ = tasks.start(self.root, "x", by="T", now=NOW)
        self.note({"tool": "Bash", "command": "ls", "changes_files": False})

    def note(self, line):
        line["ts"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        ledger.append(self.root / ".evidence" / ".ledger" / "s1.jsonl", line)

    def edit(self, name, text="changed\n"):
        time.sleep(0.05)
        write(self.root / name, text)
        self.note({"tool": "Edit", "file_path": name, "changes_files": True})

    def run_it(self, reads=("app.py", "src/**"), command=None):
        return tasks.run_check(self.root, "count", command or self.COUNT, reads=reads)[0]

    def test_an_edit_to_another_file_doesnt_run_it_again(self):
        self.run_it()
        self.edit("README.md")
        text = self.run_it()
        self.assertIn("Not run again: none of the files it reads (app.py, src/**) has changed since it ran.", text)
        self.assertTrue(text.endswith("exit code: 0\nSaved: logs/01-count.log"), text)

    def test_a_change_to_a_file_it_reads_runs_it_again(self):
        for name in ("app.py", "src/lib.py", "src/new/added.py"):
            with self.subTest(name=name):
                self.run_it()
                self.edit(name)
                self.assertNotIn("Not run again", self.run_it())

    def test_a_removed_file_it_reads_runs_it_again(self):
        self.run_it()
        (self.root / "src" / "lib.py").unlink()
        self.note({"tool": "Bash", "command": "ls", "changes_files": False})
        self.assertNotIn("Not run again", self.run_it())

    def test_an_ignored_file_it_reads_runs_it_again(self):
        write(self.root / ".gitignore", ".env\n")
        self.run_it(reads=("app.py", ".env"))
        time.sleep(0.05)
        write(self.root / ".env", "KEY=2\n")
        self.note({"tool": "Edit", "file_path": ".env", "changes_files": False, "ignored": True})
        self.assertNotIn("Not run again", self.run_it(reads=("app.py", ".env")))

    def test_a_command_that_changes_files_runs_it_again(self):
        self.run_it()
        self.note({"tool": "Bash", "command": "npm install", "changes_files": True})
        self.assertNotIn("Not run again", self.run_it())

    def test_path_a_failure_and_a_database_run_it_again(self):
        self.run_it()
        self.edit("README.md")
        with unittest.mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", "") + os.pathsep + "newtool"}):
            self.assertNotIn("Not run again", self.run_it())
        failing = PY + ' -c "raise SystemExit(4)"'
        self.run_it(command=failing)
        self.edit("README.md", "again\n")
        self.assertNotIn("Not run again", self.run_it(command=failing))
        with unittest.mock.patch.object(tasks.unchanged, "DATABASE", re.compile("python")):
            self.run_it()
            self.edit("README.md", "third\n")
            self.assertNotIn("Not run again", self.run_it())

    def test_without_reads_any_edit_runs_it_again(self):
        self.run_it(reads=None)
        self.edit("README.md")
        self.assertNotIn("Not run again", self.run_it(reads=None))

    def test_reads_are_parsed_and_a_line_without_them_means_any_file(self):
        from exhibit_core import checks
        path = write(self.task / "CRITERIA.md", "# C\n\n1. a\n   test [reads: src/**, app.py]: python a.py\n"
                     "2. b\n   check [baseline] [reads: x/]: python b.py\n3. c\n   test: python a.py\n"
                     "4. d\n   test [reads: y]: python c.py\n5. e\n   test [reads: z]: python c.py\n")
        found = {check.command: check for check in checks.parse(path)}
        self.assertIsNone(found["python a.py"].reads, "#3 runs it without saying")
        self.assertEqual((found["python b.py"].reads, found["python b.py"].baseline), (("x/",), True))
        self.assertEqual(found["python c.py"].reads, ("y", "z"))

    def test_a_malformed_list_is_a_config_problem(self):
        from exhibit_core import config
        for text in ("reuse: yes\n", "reuse:\n  - check: x\n", "reuse:\n  - check: x\n    reads: []\n",
                     "reuse:\n  - check: x\n    reads: [a]\n    extra: 1\n"):
            write(self.root / "exhibit.yml", text)
            values, problem = config.settings(self.root)
            self.assertIn("reuse must be a list", problem or "", text)
            self.assertEqual(values["reuse"], [])

    def test_the_teams_list_wins(self):
        write(self.root / "exhibit.yml", "reuse:\n  - check: %s\n    reads: [README.md]\n"
              % json.dumps(self.COUNT.replace(" -c", "   -c")))
        self.assertEqual(tasks.declared_reads(self.root, self.COUNT, ("app.py",)), ("README.md",))
        self.assertEqual(tasks.declared_reads(self.root, "other", ("app.py",)), ("app.py",))
        self.run_it()
        self.edit("app.py")
        self.assertIn("none of the files it reads (README.md)", self.run_it(), "the team said it reads only README.md")
        self.edit("README.md")
        self.assertNotIn("Not run again", self.run_it())


class UnchangedTest(unittest.TestCase):
    """A check that already ran in this task isn't run again while nothing has changed."""
    COUNT = PY + ' -c "import pathlib; print(len(pathlib.Path(\'app.py\').read_text()))"'

    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "x", by="T", now=NOW)
        self.note({"tool": "Bash", "command": "ls", "changes_files": False})

    def note(self, line):
        line["ts"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        ledger.append(self.root / ".evidence" / ".ledger" / "s1.jsonl", line)

    def test_the_saved_result_is_given_when_nothing_changed(self):
        first, code = tasks.run_check(self.root, "count", self.COUNT)
        again, same = tasks.run_check(self.root, "count", self.COUNT)
        self.assertEqual((code, same), (0, 0))
        self.assertIn("Not run again: nothing has changed since it ran.", again)
        self.assertTrue(again.endswith("exit code: 0\nSaved: logs/01-count.log"), again)
        self.assertEqual(sorted(p.name for p in (self.task / "logs").glob("*.log")), ["01-count.log"])
        self.assertIn("Saved: logs/02-count.log", tasks.run_check(self.root, "count", self.COUNT, again=True)[0])

    def test_a_failed_check_always_runs_again(self):
        tasks.run_check(self.root, "fail", PY + ' -c "raise SystemExit(4)"')
        text, code = tasks.run_check(self.root, "fail", PY + ' -c "raise SystemExit(4)"')
        self.assertEqual(code, 4)
        self.assertNotIn("Not run again", text)
        self.assertIn("Saved: logs/02-fail.log", text)

    def test_it_runs_again_when_path_changes(self):
        tasks.run_check(self.root, "count", self.COUNT)
        with unittest.mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", "") + os.pathsep + "newtool"}):
            self.assertNotIn("Not run again", tasks.run_check(self.root, "count", self.COUNT)[0])

    def test_it_runs_again_after_any_change(self):
        tasks.run_check(self.root, "count", self.COUNT)
        time.sleep(0.05)
        write(self.root / "app.py", "changed\n")
        self.assertNotIn("Not run again", tasks.run_check(self.root, "count", self.COUNT)[0])

    def test_it_runs_again_after_an_edit_the_ledger_records_even_if_undone(self):
        tasks.run_check(self.root, "count", self.COUNT)
        self.note({"tool": "Edit", "file_path": "app.py", "changes_files": True})
        self.assertNotIn("Not run again", tasks.run_check(self.root, "count", self.COUNT)[0])

    def test_evidence_edits_dont_count(self):
        tasks.run_check(self.root, "count", self.COUNT)
        self.note({"tool": "Write", "file_path": ".evidence/%s/CRITERIA.md" % self.task.name, "changes_files": True})
        self.assertIn("Not run again", tasks.run_check(self.root, "count", self.COUNT)[0])

    def test_it_always_runs_without_a_ledger_a_database_or_a_check_that_changes_files(self):
        import shutil
        shutil.rmtree(str(self.root / ".evidence" / ".ledger"))
        tasks.run_check(self.root, "count", self.COUNT)
        self.assertNotIn("Not run again", tasks.run_check(self.root, "count", self.COUNT)[0])
        self.note({"tool": "Bash", "command": "ls", "changes_files": False})
        database = PY + ' -c "print(1)" # duckdb'
        tasks.run_check(self.root, "db", database)
        self.assertNotIn("Not run again", tasks.run_check(self.root, "db", database)[0])
        writes = PY + ' -c "import pathlib; pathlib.Path(\'out.txt\').write_text(\'x\')"'
        tasks.run_check(self.root, "w", writes)
        self.assertNotIn("Not run again", tasks.run_check(self.root, "w", writes)[0])

    def test_command_line_again(self):
        cli(self.root, "run", "count", "--", *self.COUNT_WORDS)
        self.assertIn("Not run again", cli(self.root, "run", "count", "--", *self.COUNT_WORDS).stdout)
        self.assertNotIn("Not run again", cli(self.root, "run", "count", "--again", "--", *self.COUNT_WORDS).stdout)

    COUNT_WORDS = (sys.executable, "-c", "import pathlib; print(len(pathlib.Path('app.py').read_text()))")


class FinishTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "Totals", by="Priya Shah", now=NOW)
        write(self.task / "CRITERIA.md", "# Criteria — Totals\nBy: Priya Shah\nRequest: x\n\n1. [keep] One row per order\n"
              "2. The total adds up | exactly\n\nBaselines: none\n")

    def test_outline_has_a_row_per_criterion_and_the_fingerprint(self):
        text = tasks.finish(self.root, now=NOW)
        value = fingerprint(self.root)
        self.assertTrue(text.startswith("Fingerprint: %s\n" % value), text)
        for wanted in ("# EXHIBIT — Totals", "Completed: 2026-12-17T09:30:00+00:00", "By: Priya Shah",
                       "| 1 | One row per order | `<the command you ran>` |", "| 2 | The total adds up \\| exactly |",
                       "Then run: exhibit.py validate"):
            self.assertIn(wanted, text)
        self.assertNotIn("[keep]", text)

    def test_a_task_folder_named_from_the_repo(self):
        relative = self.task.relative_to(self.root).as_posix()
        done = cli(self.root, "finish", relative)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Write %s/EVIDENCE.md" % relative, done.stdout)
        write(self.task / "CRITERIA.md", "# CRITERIA — Totals\n\n1. One row per order\n")
        self.assertIn("# EXHIBIT — Totals\n", tasks.finish(self.root, now=NOW))

    def test_validate_prints_the_verdict_the_rows_give(self):
        write(self.task / "logs" / "01.log", "ok\n")
        write(self.task / "EVIDENCE.md", "# EXHIBIT\nFingerprint: %s\nBy: P\n\n| # | Criterion | Check | Result | Proof |\n"
              "|---|---|---|---|---|\n| 1 | a | by eye | PASS | ok · logs/01.log |\n| 2 | b | — | UNVERIFIED (no data) | — |\n\n"
              "VERDICT: DONE WITH 1 UNVERIFIED\nNeed to check separately: #2 b\n" % fingerprint(self.root))
        done = cli(self.root, "validate")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("The rows give: DONE WITH 1 UNVERIFIED", done.stdout)

    def test_without_criteria(self):
        (self.task / "CRITERIA.md").unlink()
        self.assertRaisesRegex(tasks.TaskError, "no CRITERIA.md", tasks.finish, self.root)
        self.assertEqual(cli(self.root, "finish").returncode, 2)


class DocsSyncTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        tasks.start(self.root, "x", by="T", now=NOW)
        case = dict.fromkeys(testdocs.COLUMNS[testdocs.CASES], "x")
        write(self.root / "docs" / "testing" / "requirements.csv", ",".join(testdocs.COLUMNS[testdocs.REQUIREMENTS]) +
              "\nREQ-001,It works,User,Active,T,2026-12-17\n")
        rows = [dict(case, ID="TC-001", Requirements="REQ-001", Type="Automated", Status="Active",
                     **{"Steps or command": PY + ' -c "print(1)"', "Added on": "2026-12-17"}),
                dict(case, ID="TC-002", Requirements="REQ-001", Type="Automated", Status="Active",
                     **{"Steps or command": "rm -rf build", "Added on": "2026-12-17"}),
                dict(case, ID="TC-003", Requirements="REQ-001", Type="Manual", Status="Active", **{"Added on": "2026-12-17"})]
        docs = testdocs.load(self.root)
        docs.cases[:] = rows
        testdocs.save(docs)

    def test_one_command_and_short_output(self):
        done = cli(self.root, "docs", "sync")
        self.assertNotIn("PASS     TC-001", done.stdout, "passing cases aren't listed")
        self.assertIn("NOT RUN  TC-002  not run, because it deletes files", done.stdout)
        self.assertIn("Manual, not run: 1 (TC-003)", done.stdout)
        self.assertIn("1 passed, 0 failed, 2 not run.", done.stdout)
        self.assertIn("Documents updated: Test-Cases.xlsx", done.stdout)
        verbose = cli(self.root, "docs", "round", "--verbose")
        self.assertIn("PASS     TC-001", verbose.stdout)


class SafetyTest(unittest.TestCase):
    def test_commands_that_change_or_delete_are_named(self):
        for command, why in (
            ("rm -rf build", "deletes files"), ("cmd /c del x", "deletes files"), ("bash -c \"rm -rf /\"", "deletes files"),
            ("Remove-Item x", "deletes files"), ("git push origin main", "publishes"), ("git reset --hard HEAD", "discards"),
            ("git clean -fd", "untracked"), ("git checkout -- .", "discards"), ("dbt build --full-refresh", "from scratch"),
            ("dbt run-operation drop_all", "macro"), ("npm publish", "publishes a package"), ("terraform destroy", "infrastructure"),
            ('psql -c "update orders set total = 0"', "changes rows"), ('duckdb x.db -c "DROP TABLE t"', "drops"),
            ('snow sql -q "create or replace table t as select 1"', "creates"), ('bq query "TRUNCATE TABLE t"', "empties"),
            ('sqlcmd -Q "INSERT INTO t VALUES (1)"', "adds rows"), ('mysql -e "DELETE FROM t"', "deletes rows"),
            ("git branch -D old-work", "deletes a branch"), ("git branch -d old-work", "deletes a branch"),
            ("git branch --delete old-work", "deletes a branch"), ("git -C repo branch -D old-work", "deletes a branch"),
            ('git -C "my repo" push', "publishes"), ("git -c core.pager=cat --git-dir .git reset --hard", "discards"),
            ("git -C repo clean -fd", "untracked"), ("git --work-tree=x checkout -- .", "discards"), ("git -C r stash", "moves"),
        ):
            with self.subTest(command=command):
                self.assertIn(why, safety.reason(command) or "")

    def test_commands_that_write_to_files_are_refused(self):
        for command, why in (
            ("echo x > out.txt", "into a file"), ("pytest >> log.txt", "into a file"), ("cmd 2>errors.txt", "into a file"),
            ("cat <<EOF > notes.md\nx\nEOF", "into a file"), ("cat a | tee b", "writes to files"), ("mv a b", "writes to files"),
            ("move a b", "writes to files"), ("touch x", "writes to files"), ("sed -i s/a/b/ f", "in place"),
            ("sed -ni s/a/b/p f", "in place"), ("Set-Content a.txt b", "writes to files"), ("Get-Date | Out-File a.txt", "writes"),
            ("Rename-Item a b", "writes to files"), ("Move-Item a b", "writes to files"),
            ('python -c "open(\'x\', \'w\').write(\'1\')"', "writes to files"),
            ('python -c "import pathlib; pathlib.Path(\'x\').write_text(\'1\')"', "writes to files"),
            ('node -e "require(\'fs\').writeFileSync(\'a\', \'b\')"', "writes to files"),
        ):
            with self.subTest(command=command):
                self.assertIn(why, safety.reason(command) or "")

    def test_output_to_nothing_and_quoted_comparisons_still_run(self):
        for command in ("pytest > /dev/null 2>&1", "dir > NUL", "Get-Date > $null", 'psql -c "select 1" 2>&1',
                        'dbt show --inline "select * from t where a > 1"', "grep 'a > b' notes.md", "sed -n 1,5p f",
                        'python -c "print(open(\'x\').read())"', 'python -c "open(\'x\', \'rb\').read()"', "echo $((1>2))",
                        "npm test -- --reporter=dot", "grep -rn tee src"):
            with self.subTest(command=command):
                self.assertIsNone(safety.reason(command))

    def test_git_options_cannot_make_it_slow(self):
        """Each git option can be read only one way: no command takes long to check."""
        import time
        for command in ("git " + "-c -c " * 1500, "git " + "--git-dir -c " * 1500, "git -c " + '"' * 3000,
                        "git " + "-c x " * 2000 + "status"):
            started = time.time()
            safety.reason(command)
            self.assertLess(time.time() - started, 1, command[:30])

    def test_reading_is_fine(self):
        for command in ("dbt build --select fct_orders+", "dbt test", 'dbt show --inline "select count(*) from {{ ref(\'t\') }}"',
                        "pytest -q", "npm run format -- --check", "git status", "git diff --stat", "python scripts/reset.py --help",
                        'duckdb x.db -c "select * from t where note = \'drop table x\'"', 'pytest -k "not drop"',
                        "python -m unittest -v tests.test_x", "make test", "npm test", "git branch feature-d",
                        "git branch --list", "git branch --show-current",
                        "git -C repo status", "git -c color.ui=never log --oneline", "git -C repo diff --stat"):
            with self.subTest(command=command):
                self.assertIsNone(safety.reason(command))

    def test_sql_comments_and_values_are_ignored(self):
        self.assertIsNone(safety.sql_writes("-- delete from t\nselect 'update t set a = 1' as x /* drop table t */"))
        self.assertEqual(safety.sql_writes("select 1;\nDelete From t"), "deletes rows")


class WritingSqlTest(unittest.TestCase):
    def test_validate_reports_a_saved_query_that_writes(self):
        root = temp_repo(self)
        task, _ = tasks.start(root, "x", by="T", now=NOW)
        write(task / "q" / "01-keys.sql", "select count(*) from t -- not: delete from t\n")
        self.assertNotIn("WRITES_DATA", cli(root, "validate").stdout)
        write(task / "q" / "02-fix.sql", "UPDATE orders SET total = 0;\n")
        self.assertIn("WRITES_DATA: q/02-fix.sql changes rows. Checks must only read", cli(root, "validate").stdout)


class OldProofTest(unittest.TestCase):
    def test_a_baseline_is_meant_to_be_from_before(self):
        root = temp_repo(self)
        task = root / ".evidence" / "20261217-0930-t-x"
        old = time.time() - 3600
        for name in ("q/00-baseline.csv", "q/01.csv"):
            write(task / name, "1\n")
            os.utime(str(task / name), (old, old))
        write(task / "EVIDENCE.md", "# E\n\n| # | Criterion | Check | Result | Proof |\n|---|---|---|---|---|\n"
              "| 1 | a | by eye | PASS | q/00-baseline.csv |\n| 2 | b | by eye | PASS | q/00-baseline.csv, q/01.csv |\n\nVERDICT: DONE\n")
        lines = [{"ts": datetime.datetime.now().astimezone().isoformat(), "file_path": "app.py", "changes_files": True}]
        found = gate._old_proof(task, gate.parse_evidence(task / "EVIDENCE.md"), lines)
        self.assertEqual([f.code for f in found], ["OLD_PROOF"])
        self.assertIn("row #2's proof", found[0].message)


if __name__ == "__main__":
    unittest.main()


class MissingProgramTest(unittest.TestCase):
    """A check whose program isn't found fails, even when a pipe makes the shell's exit code 0."""

    def setUp(self):
        self.root = temp_repo(self)
        tasks.start(self.root, "x", by="T", now=NOW)

    def test_another_programs_exit_code_doesnt_hide_a_missing_program(self):
        then = "&" if os.name == "nt" else ";"  # the shell gives the last program's exit code, 0 here
        for command in ('no-such-tool-xyz --version %s %s -c "print(1)"' % (then, PY),
                        'no-such-tool-xyz --version | %s -c "print(1)"' % PY):
            text, code = tasks.run_check(self.root, "npx", command)
            self.assertEqual(code, 9009 if os.name == "nt" else 127, text)
            self.assertIn("Exhibit: no-such-tool-xyz wasn't found, so this counts as exit code %d." % code, text)
            self.assertNotIn("Not run again", tasks.run_check(self.root, "npx", command)[0])

    def test_each_shells_message(self):
        from exhibit_core.shell import not_found
        cmd = "'npx' is not recognized as an internal or external command,\noperable program or batch file.\n"
        self.assertEqual(not_found("npx vite build | more", cmd), "npx")
        self.assertEqual(not_found("cd web && npx vite build", "/bin/sh: 1: npx: not found\n"), "npx")
        self.assertEqual(not_found("npx vite build | cat", "bash: line 1: npx: command not found\n"), "npx")

    def test_no_false_failures(self):
        from exhibit_core.shell import not_found
        cmd = "'npx' is not recognized as an internal or external command,\n"
        self.assertIsNone(not_found("npx vite build || echo skipped", cmd), "|| is the command's own fallback")
        self.assertIsNone(not_found("pytest -q", cmd), "a test may print it about a program the check doesn't run")
        self.assertIsNone(not_found("npx vite build", "  'npx' is not recognized as an internal or external command,\n"))
        text, code = tasks.run_check(self.root, "ok", PY + ' -c "print(1)"')
        self.assertEqual(code, 0)


class CompiledFilesTest(unittest.TestCase):
    """Checks write no .pyc files, and start warns when git tracks compiled files."""

    def setUp(self):
        self.root = temp_repo(self)

    def test_checks_write_no_bytecode(self):
        tasks.start(self.root, "x", by="T", now=NOW)
        text, code = tasks.run_check(self.root, "env", PY + ' -c "import sys; print(sys.dont_write_bytecode)"')
        self.assertEqual(code, 0)
        self.assertIn("True", text)

    def test_start_warns_about_tracked_compiled_files(self):
        self.assertNotIn("compiled file", tasks.start(self.root, "one", by="T", now=NOW)[1])
        write(self.root / "pkg" / "__pycache__" / "app.cpython-312.pyc", "x")
        git(self.root, "add", "-f", "pkg")
        text = tasks.start(self.root, "two", by="T", now=NOW)[1]
        self.assertIn("Note: git tracks 1 compiled file, such as pkg/__pycache__/app.cpython-312.pyc.", text)
        self.assertIn("Ask the user before you stop tracking them.", text)
        self.assertIn("compiled file", tasks.start(self.root, "three", by="T", now=NOW, small=True)[1])


class QuietOutputTest(unittest.TestCase):
    """A check that passed shows its summary, not its progress lines; the saved file keeps everything."""
    PYTEST = ["tests/test_cart.py ........                [ 40%]", "tests/test_tax.py ....s.....   [100%]",
              "18 passed, 1 skipped in 0.52s"]
    UNITTEST = ["..........", "..s.", "-" * 70, "Ran 14 tests in 0.2s", "", "OK"]
    LISTING = ["dist/assets/chunk-%d.js   %d.42 kB | gzip: 1.10 kB" % (n, n) for n in range(8)]

    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "x", by="T", now=NOW)

    def printing(self, lines, code=0):
        return PY + ' -c "import sys; print(%r); raise SystemExit(%d)"' % ("\n".join(lines), code)

    def test_test_progress_is_left_out_and_counted(self):
        self.assertEqual(tasks.quiet(self.PYTEST), (self.PYTEST[2:], 2))
        self.assertEqual(tasks.quiet(self.UNITTEST), (self.UNITTEST[2:], 2))
        text, code = tasks.run_check(self.root, "tests", self.printing(self.PYTEST))
        self.assertEqual(code, 0)
        self.assertIn("... 2 progress and file list lines left out; they're in the file\n18 passed", text)
        self.assertIn("[ 40%]", (self.task / "logs" / "01-tests.log").read_text(encoding="utf-8"))

    def test_a_failure_a_lone_value_and_a_short_listing_are_kept(self):
        text, code = tasks.run_check(self.root, "tests", self.printing(self.PYTEST, 1))
        self.assertEqual(code, 1)
        self.assertIn("[ 40%]", text)
        self.assertNotIn("left out", text)
        self.assertEqual(tasks.quiet(["F", ".", "E", "x", "42"]), (["F", ".", "E", "x", "42"], 0))
        self.assertEqual(tasks.quiet(self.LISTING[:5] + ["built in 2.1s"]), (self.LISTING[:5] + ["built in 2.1s"], 0))

    def test_a_long_listing_cant_push_the_summary_off_screen(self):
        lines = ["vite v5.0.0 building for production..."] + self.LISTING * 10 + ["built in 2.1s"]
        self.assertEqual(tasks.quiet(lines), ([lines[0], "built in 2.1s"], 80))
        text, code = tasks.run_check(self.root, "build", self.printing(lines), most=12)
        self.assertIn("built in 2.1s", text)
        self.assertIn("80 progress and file list lines left out", text)
        self.assertNotIn("chunk-", text)


class ShellTest(unittest.TestCase):
    """Checks run in the shell exhibit.yml chooses; without one, verify warns about what cmd.exe can't start."""

    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "x", by="T", now=NOW)

    def choose(self, name):
        write(self.root / "exhibit.yml", "shell: %s\n" % name)

    def test_cmd_path_notes_name_only_a_program_path_with_a_slash(self):
        from exhibit_core import shell
        from exhibit_core.checks import Check
        checks = [Check("./node_modules/.bin/vite build", "test", False, [1]), Check("npx vite build", "test", False, [2]),
                  Check('"node_modules/.bin/vite" build', "test", False, [3]),
                  Check("curl https://example.com/health", "check", False, [4]),
                  Check("cd web && bin/check --all", "test", False, [5])]
        with unittest.mock.patch.object(shell, "WINDOWS", True):
            notes = shell.cmd_path_notes(self.root, checks)
            self.assertEqual(len(notes), 2, notes)
            self.assertTrue(notes[0].startswith("Note: #1 runs ./node_modules/.bin/vite, which cmd.exe can't start"))
            self.assertIn("#5 runs bin/check", notes[1])
            self.choose("bash")
            self.assertEqual(shell.cmd_path_notes(self.root, checks), [])
        with unittest.mock.patch.object(shell, "WINDOWS", False):
            (self.root / "exhibit.yml").unlink()
            self.assertEqual(shell.cmd_path_notes(self.root, checks), [])

    def test_bash_runs_the_check_with_its_exit_code(self):
        from exhibit_core import shell
        if not shell._bash():
            self.skipTest("no bash here")
        self.choose("bash")
        here = sys.executable.replace("\\", "/")
        text, code = tasks.run_check(self.root, "b", 'x=4; echo "in bash $x"; "%s" -c "raise SystemExit(3)"' % here)
        self.assertEqual(code, 3, text)
        self.assertIn("in bash 4", text)

    def test_powershell_runs_the_check_with_its_exit_code(self):
        import shutil
        if not (shutil.which("pwsh") or shutil.which("powershell")):
            self.skipTest("no PowerShell here")
        self.choose("powershell")
        text, code = tasks.run_check(self.root, "p", '$x = 4; Write-Output "in powershell $x"; & "%s" -c "raise SystemExit(3)"'
                                     % sys.executable)
        self.assertEqual(code, 3, text)
        self.assertIn("in powershell 4", text)
        self.assertEqual(tasks.run_check(self.root, "ok", 'Write-Output "fine"')[1], 0)
        self.assertEqual(tasks.run_check(self.root, "cmdlet", "Get-Item no-such-file-xyz")[1], 1)

    def test_a_missing_shell_is_reported(self):
        from exhibit_core import shell
        self.choose("bash")
        with unittest.mock.patch.object(shell, "_bash", lambda: None):
            text, code = tasks.run_check(self.root, "b", "echo hi")
        self.assertEqual(code, 9009 if os.name == "nt" else 127)
        self.assertIn("Exhibit: exhibit.yml says shell: bash, but bash isn't on this computer.", text)

    def test_any_other_shell_is_a_config_error(self):
        from exhibit_core import config
        self.choose("zsh")
        values, problem = config.settings(self.root)
        self.assertIn("shell must be bash or powershell", problem)
        self.assertIsNone(values["shell"])

    def test_the_read_only_rules_apply_in_every_shell(self):
        for command in ("ri build -Recurse", "Remove-Item build", "rm -rf build", "del /q build", "x; ri y"):
            self.assertIsNotNone(safety.reason(command), command)
        self.assertIsNone(safety.reason("git rev-parse HEAD"))
        self.choose("powershell")
        self.assertEqual(tasks.run_check(self.root, "del", "ri app.py")[1], 3)
        self.assertTrue((self.root / "app.py").exists())

