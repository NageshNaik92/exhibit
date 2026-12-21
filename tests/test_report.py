import shutil
import unittest

from tests.helpers import ROOT, cli, git, temp_repo, write

from exhibit_core import ledger
from exhibit_core.fingerprint import fingerprint
from exhibit_core.report import NO_EVIDENCE, render_latest, render_pr

FIXTURES = ROOT / "tests" / "fixtures" / "evidence"
TASK = "20261213-0930-priya-shah-sample"


class ReportCase(unittest.TestCase):
    def setUp(self):
        self.repo = temp_repo(self)

    def add_task(self, fixture, name=TASK, current_fingerprint=True):
        task = self.repo / ".evidence" / name
        shutil.copytree(str(FIXTURES / fixture / "input"), str(task))
        if current_fingerprint:
            path = task / "EVIDENCE.md"
            text = path.read_text(encoding="utf-8")
            write(path, text.replace("3f9a1c0b7e42", fingerprint(self.repo)[:12]))
        return task


class RenderTest(ReportCase):
    def test_no_evidence(self):
        self.assertEqual(render_latest(self.repo), NO_EVIDENCE)
        self.assertEqual(render_pr(self.repo), NO_EVIDENCE)

    def test_latest_says_whether_the_fingerprint_matches(self):
        self.add_task("good-done")
        self.assertIn("Fingerprint matches: yes", render_latest(self.repo))
        self.assertNotIn("Fingerprint matches", render_pr(self.repo))
        write(self.repo / "app.py", "print(2)\n")
        self.assertIn("Fingerprint matches: no", render_latest(self.repo))
        self.assertIn("Fingerprint matches: no", render_pr(self.repo))

    def test_unavailable_fingerprint_is_unknown(self):
        path = self.add_task("good-done", current_fingerprint=False) / "EVIDENCE.md"
        write(path, path.read_text(encoding="utf-8").replace("3f9a1c0b7e42", "UNAVAILABLE"))
        self.assertIn("Fingerprint matches: unknown", render_latest(self.repo))

    def test_mentions_a_newer_task_without_evidence(self):
        self.add_task("good-done")
        (self.repo / ".evidence" / "20261214-0900-sam-lee-started").mkdir()
        text = render_latest(self.repo)
        self.assertIn("EXHIBIT — Sample", text)
        self.assertIn("Newer task without evidence: .evidence/20261214-0900-sam-lee-started", text)

    def test_pr_has_summary_table_and_unlinked_private_proof(self):
        self.add_task("good-unverified")
        text = render_pr(self.repo)
        self.assertTrue(text.startswith("**DONE WITH 1 UNVERIFIED** · 1 passed, 0 failed, 1 unverified\n"))
        self.assertIn("| # | Criterion | Check | Result | Proof |\n|---|", text)
        self.assertIn("<summary>Proof files (1)</summary>", text)
        self.assertIn("- `logs/01.log`", text)
        self.assertIn("aren't in Git", text)

    def test_pr_links_proof_that_is_in_git(self):
        self.add_task("good-done")
        git(self.repo, "add", "-A")
        text = render_pr(self.repo)
        self.assertIn("- [logs/01.log](.evidence/%s/logs/01.log)" % TASK, text)
        self.assertNotIn("aren't in Git", text)

    def test_problems_are_shown(self):
        self.add_task("done-with-fail")
        self.assertIn("Problem: verdict says DONE but row #2 is FAIL", render_latest(self.repo))
        self.assertIn("- verdict says DONE but row #2 is FAIL", render_pr(self.repo))


class LimitsReachedTest(ReportCase):
    """A person reading the report or the pull request learns what Exhibit's limits did while the task was worked on."""

    def setUp(self):
        super().setUp()
        self.add_task("good-done")
        self.path = ledger.ledger_path(self.repo, "s1")

    def test_nothing_is_said_when_no_limit_was_reached(self):
        ledger.mark(self.path, "start", fingerprint="x")
        self.assertNotIn("Limits reached", render_latest(self.repo))
        self.assertNotIn("Limits reached", render_pr(self.repo))

    def test_each_limit_reached_since_the_task_began_is_listed(self):
        ledger.append(self.path, {"ts": "2026-12-12T09:00:00.000+11:00", "event": "limit", "limit": "same_failure",
                                  "command": "npm test", "count": 5})
        ledger.mark(self.path, "limit", limit="same_failure", prompt="p1", command="pytest -q", count=5)
        ledger.mark(ledger.ledger_path(self.repo, "s2"), "circle", prompt="p1", file="app.py", times=2)
        stopped = "Stopped the agent: `pytest -q` failed 5 times in a row, with no file changed in between"
        circle = "Warned the agent that `app.py` went back to an earlier version twice in one request"
        latest = render_latest(self.repo)
        self.assertIn("Limits reached since this task began:\n- %s\n- %s" % (stopped, circle), latest)
        self.assertNotIn("npm test", latest, "it was before the task began")
        self.assertIn("**Limits reached**\n\n- %s\n- %s" % (stopped, circle), render_pr(self.repo))


class CliTest(ReportCase):
    def test_fingerprint(self):
        full = cli(self.repo, "fingerprint")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertRegex(full.stdout, r"\A[0-9a-f]{64}\n\Z")
        self.assertEqual(cli(self.repo, "fingerprint", "--short").stdout.strip(), full.stdout[:12])

    def test_fingerprint_is_the_same_from_a_subfolder(self):
        (self.repo / "sub").mkdir()
        self.assertEqual(cli(self.repo / "sub", "fingerprint").stdout, cli(self.repo, "fingerprint").stdout)

    def test_report(self):
        self.add_task("good-done")
        self.assertIn("EXHIBIT — Sample", cli(self.repo, "report").stdout)
        self.assertTrue(cli(self.repo, "report", "--pr").stdout.startswith("**DONE**"))

    def test_validate_exit_codes(self):
        self.assertEqual(cli(self.repo, "validate").returncode, 2, "no task folder")
        task = self.add_task("good-done")
        self.assertEqual(cli(self.repo, "validate").returncode, 0)
        self.assertEqual(cli(self.repo, "validate", str(task)).returncode, 0)
        bad = self.add_task("done-with-fail", "20261214-0900-sam-lee-bad")
        result = cli(self.repo, "validate", str(bad))
        self.assertEqual(result.returncode, 1)
        self.assertIn("VERDICT_MISMATCH: ", result.stdout)

    def test_no_command_prints_help(self):
        result = cli(self.repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("fingerprint", result.stdout)


if __name__ == "__main__":
    unittest.main()
