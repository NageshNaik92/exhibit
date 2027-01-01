"""Quick verify by default, verify --full, and Git's pre-commit and pre-push hooks."""
import os
import shutil
import subprocess
import time
import unittest

from tests.helpers import cli, git, temp_repo, write

from exhibit_core import accepted, githooks, ledger, tasks, testdocs
from exhibit_core.fingerprint import fingerprint

SESSION = "s1"
OK = 'python -c "print(42)"'
BAD = 'python -c "raise SystemExit(1)"'
EVIDENCE = """# EXHIBIT
Fingerprint: {print}
By: Test

| # | Criterion | Check | Result | Proof |
|---|---|---|---|---|
| 1 | The total is right | by eye | {result} | 5 = 5 · q/01.csv |

VERDICT: {verdict}
"""


class Project(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / ".evidence" / ".gitignore", "*\n")
        self.task = self.root / ".evidence" / time.strftime("%Y%m%d-%H%M-test-totals")

    def edit(self, name="app.py", text="print(2)\n", seconds_ago=0):
        write(self.root / name, text)
        line = ledger.describe({"hook_event_name": "PostToolUse", "session_id": SESSION, "tool_name": "Edit",
                                "tool_input": {"file_path": name}, "tool_response": {}}, self.root)
        if seconds_ago:
            line["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S.000+00:00", time.gmtime(time.time() - seconds_ago))
        ledger.append(ledger.ledger_path(self.root, SESSION), line)

    def evidence(self, verdict="DONE", proof=True, result="PASS"):
        write(self.task / "CRITERIA.md", "# CRITERIA\nRequest: x\n\n1. The total is right\n")
        if proof:
            write(self.task / "q" / "01.csv", "5\n")
        path = write(self.task / "EVIDENCE.md", EVIDENCE.format(print=fingerprint(self.root), verdict=verdict, result=result))
        past = time.time() - 30
        os.utime(str(path), (past, past))

    def criteria(self, body):
        task, _ = tasks.start(self.root, "Totals", by="Priya Shah")
        write(task / "CRITERIA.md", "# CRITERIA\nRequest: Add the total\n\n" + body)
        return task


class QuickVerifyTest(Project):
    def test_verify_runs_no_round_and_full_does(self):
        self.criteria("1. [keep] The total is right\n   test: %s\n" % OK)
        quick = cli(self.root, "verify")
        self.assertEqual(quick.returncode, 0, quick.stdout + quick.stderr)
        self.assertIn("Test round: not run", quick.stdout)
        self.assertEqual(testdocs.load(self.root).rounds, [], "no round recorded")
        self.assertEqual(len(testdocs.load(self.root).cases), 1, "the test case is still added")
        full = cli(self.root, "verify", "--full")
        self.assertEqual(full.returncode, 0, full.stdout + full.stderr)
        self.assertIn("Test round: 1 passed, 0 failed, 0 not run", full.stdout)
        self.assertEqual(len({item["round"] for item in testdocs.load(self.root).rounds}), 1)


class PrecommitTest(Project):
    def test_matching_evidence_passes(self):
        self.edit(seconds_ago=60)
        self.evidence()
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 0, lines)
        self.assertIn("match the evidence", lines[0])

    def test_an_agent_edit_after_the_evidence_stops_it(self):
        self.evidence()
        self.edit()
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 1)
        self.assertIn("Exhibit: the agent changed app.py after its latest evidence", lines[0])
        self.assertIn("--no-verify", lines[-1])

    def test_agent_work_without_any_evidence_stops_it(self):
        self.edit()
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 1)
        self.assertIn("there's no evidence", lines[0])

    def test_a_persons_own_change_passes_silently(self):
        self.evidence()
        write(self.root / "app.py", "print(3)\n")  # no ledger line: a person did it
        self.assertEqual(githooks.precommit(self.root), ([], 0))

    def test_no_ledger_and_no_evidence_passes(self):
        write(self.root / "app.py", "print(3)\n")
        self.assertEqual(githooks.precommit(self.root), ([], 0))

    def test_an_accepted_change_passes(self):
        self.evidence()
        self.edit()
        accepted._save(self.root, "checked by hand", ["#1"], fingerprint(self.root))
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 0, lines)
        self.assertIn("accepted these files", lines[0])

    def test_not_done_or_broken_evidence_stops_it(self):
        self.edit(seconds_ago=60)
        self.evidence(verdict="NOT DONE", result="FAIL")
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 1)
        self.assertIn("says NOT DONE", lines[0])
        (self.task / "q" / "01.csv").unlink()
        self.evidence(proof=False)
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 1)
        self.assertIn("has a problem", lines[0])

    def test_warn_mode_only_warns(self):
        write(self.root / "exhibit.yml", "gate:\n  mode: warn\n")
        self.edit()
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 0)
        self.assertIn("only warns", lines[-1])


class ForgedRecordTest(Project):
    """A decision in docs/testing/accepted/ that the agent could have written doesn't let its commit through."""

    def decide(self):
        self.evidence()
        self.edit()
        return accepted._save(self.root, "checked by hand", ["#1"], fingerprint(self.root))

    def touch(self, command="echo x > docs/testing/accepted/forged.json"):
        line = {"v": 1, "ts": ledger.now(), "session": SESSION, "tool": "Bash", "command": command}
        ledger.append(ledger.ledger_path(self.root, SESSION), line)

    def test_a_record_after_the_agent_touched_the_records_doesnt_count(self):
        self.decide()
        self.touch()
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 1, lines)
        self.assertIn("the agent changed app.py", lines[0])

    def test_the_users_own_acceptance_of_it_still_counts(self):
        record = self.decide()
        self.touch("cat .evidence/.ledger/s1.jsonl")
        ledger.mark(ledger.ledger_path(self.root, SESSION), "accepted", fingerprint=fingerprint(self.root), record=record["name"])
        lines, code = githooks.precommit(self.root)
        self.assertEqual(code, 0, lines)
        self.assertIn("accepted these files", lines[0])

    def test_a_touch_before_the_record_leaves_it_alone(self):
        self.touch()
        path = ledger.ledger_path(self.root, SESSION)
        lines = ledger.read(path)
        lines[-1]["ts"] = "2000-01-01T00:00:00.000+00:00"
        path.write_text("".join(__import__("json").dumps(line) + "\n" for line in lines), encoding="utf-8")
        self.decide()
        self.assertEqual(githooks.precommit(self.root)[1], 0)


class PrepushTest(Project):
    def test_runs_every_case_without_touching_docs(self):
        self.criteria("1. [keep] The total is right\n   test: %s\n" % OK)
        self.assertEqual(cli(self.root, "verify").returncode, 0)
        write(ledger.ledger_path(self.root, SESSION), "")  # an agent session with no edits
        before = {path: path.read_bytes() for path in (self.root / "docs").rglob("*") if path.is_file()}
        lines, code = githooks.prepush(self.root, timeout=60)
        self.assertEqual(code, 0, lines)
        self.assertIn("1 passed, 0 failed", lines[-1])
        lines, code = githooks.prepush(self.root, timeout=60)
        self.assertEqual(code, 0, lines)
        self.assertIn("so nothing ran", lines[0])
        after = {path: path.read_bytes() for path in (self.root / "docs").rglob("*") if path.is_file()}
        self.assertEqual(before, after, "docs/ is left as it was")

    def test_a_failing_case_stops_the_push(self):
        self.criteria("1. [keep] The total is right\n   test: %s\n" % BAD)
        cli(self.root, "verify")
        lines, code = githooks.prepush(self.root, timeout=60)
        self.assertEqual(code, 1, lines)
        self.assertTrue(lines[0].startswith("FAIL"), lines)
        self.assertIn("0 passed, 1 failed", lines[-2])

    def test_without_test_cases_it_runs_the_newest_tasks_checks(self):
        self.assertEqual(githooks.prepush(self.root), (["Exhibit: there are no test cases or saved checks to run."], 0))
        task, _ = tasks.start(self.root, "Totals", by="Priya Shah")
        self.assertEqual(cli(self.root, "run", "--task", str(task), "answer", "--", OK).returncode, 0)
        lines, code = githooks.prepush(self.root, timeout=60)
        self.assertEqual(code, 0, lines)
        self.assertIn("newest task's checks", lines[0])


class InstallTest(Project):
    def hooks(self):
        return githooks.hooks_folder(self.root)

    def test_install_and_remove(self):
        done = githooks.install(self.root)
        self.assertEqual(len(done), 2, done)
        for name in githooks.NAMES:
            text = (self.hooks() / name).read_bytes()
            self.assertTrue(text.startswith(b"#!/bin/sh\n"))
            self.assertNotIn(b"\r", text)
            self.assertIn(githooks.MARKER.encode(), text)
            if os.name != "nt":
                self.assertTrue(os.access(str(self.hooks() / name), os.X_OK))
        self.assertEqual(githooks.remove(self.root), ["Removed pre-commit.", "Removed pre-push."])
        self.assertFalse((self.hooks() / "pre-commit").exists())
        self.assertEqual(githooks.remove(self.root), ["There were no Exhibit hooks to remove."])

    def test_someone_elses_hook_is_left_alone(self):
        mine = write(self.hooks() / "pre-commit", "#!/bin/sh\necho mine\n")
        done = githooks.install(self.root, names=("pre-commit",))
        self.assertIn("isn't Exhibit's", done[0])
        self.assertIn("precommit", done[0])
        self.assertEqual(mine.read_text(), "#!/bin/sh\necho mine\n")
        githooks.remove(self.root)
        self.assertTrue(mine.exists(), "remove takes out only Exhibit's hooks")

    def test_core_hooks_path_is_honoured(self):
        git(self.root, "config", "core.hooksPath", "githooks")
        githooks.install(self.root, names=("pre-push",))
        self.assertTrue((self.root / "githooks" / "pre-push").is_file())
        self.assertFalse((self.root / ".git" / "hooks" / "pre-push").exists())

    def test_cli(self):
        done = cli(self.root, "hooks", "install", "--only", "pre-commit")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.hooks() / "pre-commit").is_file())
        self.assertFalse((self.hooks() / "pre-push").exists())
        self.assertIn("Removed pre-commit.", cli(self.root, "hooks", "remove").stdout)

    @unittest.skipUnless(shutil.which("sh") or os.name == "nt", "needs Git's sh")
    def test_a_real_commit_is_stopped(self):
        githooks.install(self.root, names=("pre-commit",))
        self.evidence()
        self.edit()
        git(self.root, "add", "app.py")
        command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                   "commit", "-qm", "work"]
        stopped = subprocess.run(command, cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 encoding="utf-8")
        self.assertNotEqual(stopped.returncode, 0, stopped.stdout + stopped.stderr)
        self.assertIn("Exhibit: the agent changed app.py", stopped.stderr)
        self.evidence()  # evidence for the files as they are now
        passed = subprocess.run(command, cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                encoding="utf-8")
        self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)


if __name__ == "__main__":
    unittest.main()
