"""The CI check, its GitHub Action, the evals and the value formula."""
import re
import sys
import unittest

from tests.helpers import ROOT, cli, git, temp_repo, write

from exhibit_core import config, tasks

sys.path.insert(0, str(ROOT / "benchmark"))
import value  # noqa: E402

OK = 'python -c "print(42)"'


class CiTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / "exhibit.yml", "commit_evidence: true\n")
        write(self.root / ".evidence" / ".gitignore", ".ledger/\n")
        self.task, _ = tasks.start(self.root, "Totals", by="T", small=True)
        self.evidence("1. a\n   test: %s\n" % OK)

    def evidence(self, body, *results):
        write(self.task / "CRITERIA.md", "# Criteria — Totals\nBy: T\nRequest: x\n\n%s\nBaselines: none\n" % body)
        cli(self.root, "verify")
        if results:
            self.assertEqual(cli(self.root, "results", *results).returncode, 0)

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "Work")

    def test_valid_committed_evidence_passes_even_after_a_later_task_folder_rule(self):
        self.commit()
        done = cli(self.root, "ci", "--recheck")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("#1 PASS: a\nVERDICT: DONE", done.stdout)
        self.assertIn("SAME", done.stdout)

    def test_missing_stale_and_edited_evidence_fails(self):
        self.assertIn("No evidence in this commit: commit the task folder", cli(self.root, "ci").stdout, "not committed yet")
        self.commit()
        write(self.root / "app.py", "print(3)\n")
        self.commit()
        done = cli(self.root, "ci")
        self.assertEqual(done.returncode, 1)
        self.assertIn("out of date", done.stdout)
        write(self.root / "app.py", "print(1)\n")
        (self.task / "logs" / "01-c1.log").unlink()
        self.commit()
        self.assertIn("MISSING_PROOF", cli(self.root, "ci").stdout)

    def test_private_evidence_says_what_to_change(self):
        write(self.root / "exhibit.yml", "commit_evidence: false\n")
        done = cli(self.root, "ci")
        self.assertEqual(done.returncode, 1)
        self.assertIn("commit_evidence: false", done.stdout)

    def test_unverified_is_allowed_unless_the_team_says_no(self):
        self.evidence("1. a\n   test: %s\n2. b\n" % OK, "2 UNVERIFIED no phone")
        self.commit()
        self.assertEqual(cli(self.root, "ci").returncode, 0)
        self.assertEqual(cli(self.root, "ci", "--no-unverified").returncode, 1)

    def test_a_fail_never_passes(self):
        self.evidence('1. a\n   test: python -c "raise SystemExit(1)"\n')
        self.commit()
        self.assertEqual(cli(self.root, "ci").returncode, 1)


class ActionTest(unittest.TestCase):
    def test_inputs_reach_the_script_only_as_variables(self):
        text = (ROOT / "ci" / "action.yml").read_text(encoding="utf-8")
        script = text.split("run: |")[1]
        self.assertNotIn("${{", script, "an input inside the script could run as code")
        self.assertIn('"$EXHIBIT" ci', script)
        self.assertTrue((ROOT / "ci" / ".." / "scripts" / "exhibit.py").is_file())


class EvalsTest(unittest.TestCase):
    def test_three_evals_each_with_a_scaffold_and_graders(self):
        cases = sorted((ROOT / "evals").glob("*/case.yaml"))
        self.assertGreaterEqual(len(cases), 3)
        for case in cases:
            text = case.read_text(encoding="utf-8")
            self.assertIn("\nname: %s\n" % case.parent.name, text)
            self.assertTrue((case.parent / "scaffold.sh").is_file())
            self.assertGreaterEqual(len(re.findall(r"(?m)^  - name: ", text)), 3)

    def test_they_run_on_the_models_chosen_on_linux_with_none_fixed(self):
        text = (ROOT / ".github" / "workflows" / "evals.yml").read_text(encoding="utf-8")
        for part in ("model: ${{ fromJSON(inputs.models) }}", "default: '[\"haiku\"]'", "ubuntu", "workflow_dispatch",
                     "--max-cost-usd", "--runs 3 --threshold 0.66"):
            self.assertIn(part, text)
        self.assertNotRegex(text, r"claude-(haiku|sonnet|opus|fable)-\d", "no model version is fixed")
        self.assertNotIn("pull_request", text, "a pull request mustn't be able to spend the key")


class ReleaseDocumentsTest(unittest.TestCase):
    def test_each_release_gets_every_built_file_that_git_leaves_out(self):
        from exhibit_core import testdocs
        text = (ROOT / ".github" / "workflows" / "release-docs.yml").read_text(encoding="utf-8")
        for part in ["release:", "published", "contents: write", "docs build", "gh release upload"] + list(testdocs.BUILT):
            self.assertIn(part, text)
        self.assertNotIn("pull_request", text)


class ValueTest(unittest.TestCase):
    ROWS = [{"task": str(n), "minutes_by_hand": "60", "minutes_to_review": "10", "extra_cost": "0.94",
             "would_be_done_by_hand": "yes" if n % 2 else "no"} for n in range(4)]

    def test_the_formula(self):
        found = value.value(self.ROWS, 50, 1.4)
        self.assertAlmostEqual(found["per_task"], 0.5 * 50 / 60 * 70 - 0.94)
        self.assertAlmostEqual(found["break_even"], 0.94 / 70 * 60 / 0.5)

    def test_the_shipped_file_has_the_right_columns(self):
        head = (ROOT / "benchmark" / "timings.csv").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(head.split(","), value.COLUMNS)


class SettingsExampleTest(unittest.TestCase):
    def test_the_example_shows_the_new_settings(self):
        data = config.parse((ROOT / "exhibit.example.yml").read_text(encoding="utf-8"))
        self.assertEqual(data["limits"], config.DEFAULTS["limits"])


if __name__ == "__main__":
    unittest.main()
