"""Result files, masking, recheck, frozen criteria and dbt lineage: checks that read facts, never guesses."""
import json
import os
import sys
import time
import unittest

from tests.helpers import cli, git, temp_repo, write
from tests.test_gate import CRITERIA, SESSION, GateCase

from exhibit_core import config, evidence, ledger, lineage, masking, results, tasks

PY = '"%s"' % sys.executable
JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="t" tests="4">
<testcase name="a"/><testcase name="b"><failure message="x"/></testcase>
<testcase name="c"><skipped/></testcase><testcase name="d"/>
</testsuite></testsuites>
"""
# Built from parts, so that secret scanners don't take the test for a leak.
GITHUB = "gh" + "p_" + "A1b2C3d4" * 5
ANTHROPIC = "sk-" + "ant-" + "api03-" + "x" * 30
AWS = "AKIA" + "IOSFODNN7EXAMPLE"


class ResultFilesTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "Totals")

    def run_check(self, command, report=None):
        return tasks.run_check(self.root, "tests", command, report=report)

    def test_junit_counts_come_from_the_file_the_run_wrote(self):
        script = write(self.root / "make_report.py", "open('reports/junit.xml','w').write(%r)\n" % JUNIT)
        os.makedirs(str(self.root / "reports"))
        text, code = self.run_check("%s %s" % (PY, script.name), report="reports/junit.xml")
        self.assertEqual(code, 0)
        self.assertIn("Results: 2 passed, 1 failed, 1 skipped (from reports/junit.xml)", text)
        saved = (self.task / "logs" / "01-tests.log").read_text(encoding="utf-8")
        self.assertTrue(saved.rstrip().endswith("Results: 2 passed, 1 failed, 1 skipped (from reports/junit.xml)\nexit code: 0"))

    def test_an_old_report_or_a_bad_one_gives_no_counts(self):
        old = write(self.root / "reports" / "junit.xml", JUNIT)
        os.utime(str(old), (time.time() - 3600, time.time() - 3600))
        text, _ = self.run_check("%s -c \"print(1)\"" % PY, report="reports/junit.xml")
        self.assertIn("Results: none (reports/junit.xml wasn't written by this run", text)
        self.assertIsNone(results.counts(write(self.root / "bad.xml", "<testsuites><oops"), 0))
        self.assertIsNone(results.counts(write(self.root / "dtd.xml", '<!DOCTYPE x [<!ENTITY a "b">]>\n' + JUNIT), 0))
        self.assertIsNone(results.counts(write(self.root / "other.xml", "<html><testcase/></html>"), 0))

    def test_dbt_results_are_read_without_being_asked(self):
        found = {"results": [{"status": "pass"}, {"status": "success"}, {"status": "fail"}, {"status": "warn"},
                             {"status": "skipped"}, {"status": "error"}]}
        path = write(self.root / "target" / "run_results.json", json.dumps(found))
        self.assertEqual(results.counts(path, 0), (3, 2, 1, "1 warned"))
        self.assertTrue(results.is_dbt("dbt build --select fct_orders"))
        self.assertTrue(results.is_dbt('"C:/venv/Scripts/dbt.exe" test'))
        self.assertFalse(results.is_dbt("dbt show --inline 'select 1'"))
        self.assertFalse(results.is_dbt("echo dbtx build"))


class MaskingTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "Keys")

    def test_known_secrets_are_masked_in_the_saved_log_and_on_screen(self):
        line = "token %s key %s aws %s" % (GITHUB, ANTHROPIC, AWS)
        text, _ = tasks.run_check(self.root, "env", "%s -c \"print('%s')\"" % (PY, line))
        saved = (self.task / "logs" / "01-env.log").read_text(encoding="utf-8")
        for secret in (GITHUB, ANTHROPIC, AWS):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, saved)
        self.assertIn("[masked]", text)
        self.assertIn("NOT RUN, because it has a masked secret in it", tasks.recheck(self.root, run=True)[0])
        self.assertEqual(masking.mask("-----BEGIN RSA " + "PRIVATE KEY-----\nabc\n-----END RSA " + "PRIVATE KEY-----"), "[masked]")

    def test_ordinary_text_is_left_alone(self):
        plain = "order_id 123 AKIA short ghp_short sk-" + "ant-x total 1388.00 a@b.c"
        self.assertEqual(masking.mask(plain), plain)
        self.assertIsNone(masking.find(plain))

    def test_the_teams_own_patterns(self):
        write(self.root / "exhibit.yml", "mask:\n  - '[\\w.+-]+@[\\w-]+\\.[\\w.]+'\n")
        self.assertEqual(config.load(self.root)["mask"], ["[\\w.+-]+@[\\w-]+\\.[\\w.]+"])
        text, _ = tasks.run_check(self.root, "emails", "%s -c \"print('mail priya@example.com now')\"" % PY)
        self.assertIn("mail [masked] now", text)
        self.assertIn("masks the team's private patterns", "\n".join(tasks.team_rules(self.root)))
        write(self.root / "exhibit.yml", "mask:\n  - '[unclosed'\n")
        with self.assertRaises(config.ConfigError) as caught:
            config.load(self.root)
        self.assertIn("isn't a valid regular expression", str(caught.exception))
        self.assertEqual(cli(self.root, "config").returncode, 1)

    def test_validate_finds_a_secret_in_a_proof_file(self):
        write(self.task / "q" / "01.csv", "id,token\n1,%s\n" % GITHUB)
        write(self.task / "shots" / "page.png", b"\x89PNG" + GITHUB.encode())
        found = [p for p in evidence.validate_task(self.task) if p.code == "SECRET_IN_EVIDENCE"]
        self.assertEqual([p.message.split(" holds")[0] for p in found], ["q/01.csv"])
        self.assertIn("a GitHub token", found[0].message)
        write(self.task / "q" / "01.csv", "id,total\n1,1388.00\n")
        self.assertFalse([p for p in evidence.validate_task(self.task) if p.code == "SECRET_IN_EVIDENCE"])


class RecheckTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        self.task, _ = tasks.start(self.root, "Again")
        self.flag = self.root / "flag.txt"
        write(self.flag, "0")
        tasks.run_check(self.root, "flag", "%s -c \"import sys; sys.exit(int(open('flag.txt').read()))\"" % PY)
        write(self.task / "logs" / "02-wipe.log", "$ git clean -fdx\nexit code: 0\n")

    def test_listing_runs_nothing(self):
        write(self.flag, "1")
        text, same = tasks.recheck(self.root)
        self.assertTrue(same)
        self.assertIn("(nothing was run)", text)
        self.assertIn("- 02-wipe.log: git clean -fdx", text)

    def test_running_again_compares_and_never_runs_an_unsafe_command(self):
        text, same = tasks.recheck(self.root, run=True)
        self.assertTrue(same, text)
        self.assertIn("- 01-flag.log: SAME (exit code 0)", text)
        self.assertIn("- 02-wipe.log: NOT RUN, because it deletes untracked files", text)
        write(self.flag, "1")
        text, same = tasks.recheck(self.root, run=True)
        self.assertFalse(same)
        self.assertIn("- 01-flag.log: DIFFERENT. Saved: exit code 0. Now: exit code 1", text)
        done = cli(self.root, "recheck", "--run")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertEqual(cli(self.root, "recheck").returncode, 0)


class FrozenCriteriaTest(GateCase):
    def setUp(self):
        super().setUp()
        write(self.task / "CRITERIA.md", CRITERIA + "\nBaselines: none yet\n")

    def edit_project(self):
        write(self.root / "app.py", "print(2)\n")
        ledger.record({"hook_event_name": "PostToolUse", "session_id": SESSION, "tool_name": "Edit",
                       "tool_input": {"file_path": "app.py"}, "tool_response": {}}, self.root)

    def finish(self, criteria):
        write(self.task / "q" / "01.csv", "5\n")
        self.evidence()
        write(self.task / "CRITERIA.md", criteria)
        self.run_command("pytest -q")

    def test_a_silent_change_is_caught(self):
        self.edit_project()
        self.finish(CRITERIA.replace("The total is right", "The total is roughly right"))
        self.assertBlocked(self.stop(), "criterion #1 changed after the work began, with no new Changed: line")

    def test_a_removed_criterion_is_caught(self):
        self.edit_project()
        self.finish(CRITERIA.replace("2. Tests pass\n", ""))
        self.assertBlocked(self.stop(), "criterion #2 changed")

    def test_a_changed_line_or_the_baselines_line_passes(self):
        self.edit_project()
        self.finish(CRITERIA.replace("The total is right", "The total is right to the cent")
                    + "Changed: #1 the user asked for cents\nBaselines: q/00-baseline.csv\n")
        self.assertEqual(self.stop(), {})

    def test_criteria_written_after_the_first_edit_are_frozen_from_then(self):
        (self.task / "CRITERIA.md").unlink()
        self.edit_project()
        self.assertFalse([line for line in ledger.read(ledger.ledger_path(self.root, SESSION)) if line.get("event") == "criteria"])
        self.finish(CRITERIA)
        self.assertEqual(self.stop(), {})


class LineageTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / "dbt_project.yml", "name: shop\n")
        write(self.root / "models" / "fct_orders.sql", "select 1\n")
        nodes = {"model.shop.%s" % n: {"name": n, "resource_type": "model"} for n in ("stg_orders", "fct_orders", "rpt_sales")}
        nodes["test.shop.unique_fct_orders"] = {"name": "unique_fct_orders", "resource_type": "test"}
        manifest = {"nodes": nodes, "child_map": {
            "model.shop.stg_orders": ["model.shop.fct_orders"],
            "model.shop.fct_orders": ["test.shop.unique_fct_orders", "model.shop.rpt_sales", "exposure.shop.dashboard"],
            "model.shop.rpt_sales": ["exposure.shop.dashboard"]}}
        path = write(self.root / "target" / "manifest.json", json.dumps(manifest))
        os.utime(str(path), (time.time() + 5, time.time() + 5))

    def test_downstream_of_a_model_in_the_title(self):
        _, text = tasks.start(self.root, "Add item total to stg_orders")
        self.assertIn("Downstream, from target/manifest.json", text)
        self.assertIn("- stg_orders: fct_orders, rpt_sales, dashboard (exposure)", text)
        self.assertNotIn("unique_fct_orders", text)
        self.assertNotIn("dbt parse", text)

    def test_nothing_extra_without_a_named_model_or_a_manifest(self):
        self.assertEqual(lineage.downstream_note(self.root, "Fix the totals"), [])
        self.assertIn("- rpt_sales: dashboard (exposure)", lineage.downstream_note(self.root, "tidy rpt_sales"))
        (self.root / "target" / "manifest.json").unlink()
        _, text = tasks.start(self.root, "Add item total to stg_orders")
        self.assertNotIn("Downstream", text)

    def test_an_old_manifest_is_named(self):
        os.utime(str(self.root / "target" / "manifest.json"), (time.time() - 3600, time.time() - 3600))
        self.assertIn("run `dbt parse`", lineage.downstream_note(self.root, "stg_orders")[-1])


class IgnoredEditTest(GateCase):
    """The fingerprint leaves out what Git ignores, so editing such a file isn't work and isn't the last edit."""

    def edit_file(self, name, text="x\n"):
        write(self.root / name, text)
        ledger.record({"hook_event_name": "PostToolUse", "session_id": SESSION, "tool_name": "Write",
                       "tool_input": {"file_path": name}, "tool_response": {}}, self.root)

    def lines(self):
        return ledger.read(ledger.ledger_path(self.root, SESSION))

    def test_an_ignored_file_is_recorded_as_no_change(self):
        line = ledger.describe({"tool_name": "Write", "tool_input": {"file_path": "ignored.txt"}}, self.root)
        self.assertEqual((line["changes_files"], line.get("ignored")), (False, True))
        write(self.root / "new.py", "x = 1\n")
        for name in ("app.py", "new.py"):
            line = ledger.describe({"tool_name": "Edit", "tool_input": {"file_path": name}}, self.root)
            self.assertEqual((line["changes_files"], line.get("ignored")), (True, None), name)

    def test_a_folder_outside_git_is_recorded_as_before(self):
        from tests.helpers import temp_dir
        plain = temp_dir(self)
        write(plain / "ignored.txt", "x\n")
        line = ledger.describe({"tool_name": "Write", "tool_input": {"file_path": "ignored.txt"}}, plain)
        self.assertEqual((line["changes_files"], line.get("ignored")), (True, None))

    def test_editing_an_ignored_file_after_the_evidence_isnt_blocked(self):
        self.edit_file("app.py", "print(2)\n")
        self.evidence()
        self.run_command("pytest -q")
        time.sleep(2.5)  # past the gate's two-second allowance, so a counted edit would be the last one
        self.edit_file("ignored.txt", "notes\n")
        self.assertEqual(self.stop(), {})
        self.assertFalse([l for l in self.lines() if l.get("event") == "stale_note"])

    def test_editing_a_tracked_file_after_the_evidence_still_is(self):
        self.edit_file("app.py", "print(2)\n")
        self.evidence()
        self.run_command("pytest -q")
        time.sleep(2.5)
        self.edit_file("app.py", "print(3)\n")
        self.assertBlocked(self.stop(), "files changed after the evidence was captured")

    def test_only_ignored_edits_need_no_evidence_and_freeze_nothing(self):
        write(self.task / "CRITERIA.md", CRITERIA)
        self.edit_file("ignored.txt", "notes\n")
        self.assertEqual(self.stop(), {})
        self.assertFalse([l for l in self.lines() if l.get("event") == "criteria"])
