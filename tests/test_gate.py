import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.helpers import CLI, git, temp_dir, temp_repo, write

from exhibit_core import accepted, gate, ledger, report, testdocs, xlsx
from exhibit_core.fingerprint import UNAVAILABLE, fingerprint

SESSION = "s1"
CRITERIA = "# CRITERIA\nRequest: x\n\n1. The total is right\n2. Tests pass\n"
EVIDENCE = """# EXHIBIT
Fingerprint: {print}
By: Test

| # | Criterion | Check | Result | Proof |
|---|---|---|---|---|
| 1 | The total is right | {check} | {first} | 5 = 5 · q/01.csv |
| 2 | Tests pass | by eye | {second} | fine |

VERDICT: {verdict}
"""


class GateCase(unittest.TestCase):
    """A project in which the agent works and stops, without a real agent."""

    def setUp(self):
        self.root = temp_repo(self)
        self.task = self.root / ".evidence" / time.strftime("%Y%m%d-%H%M-test-totals")
        write(self.root / ".evidence" / ".gitignore", "*\n")

    def record(self, tool, seconds_ago=0, **given):
        line = ledger.describe({"hook_event_name": "PostToolUse", "session_id": SESSION, "tool_name": tool, "tool_input": given,
                                "tool_response": {"stdout": "", "stderr": ""}}, self.root)
        if seconds_ago:
            line["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S.000+00:00", time.gmtime(time.time() - seconds_ago))
        ledger.append(ledger.ledger_path(self.root, SESSION), line)

    def edit(self, text="print(2)\n", name="app.py", seconds_ago=60):
        write(self.root / name, text)
        self.record("Edit", seconds_ago, file_path=name)

    def run_command(self, command, seconds_ago=0):
        self.record("Bash", seconds_ago, command=command)

    def evidence(self, check="`pytest -q`", first="PASS", second="PASS", verdict="DONE", proof=True, value=None):
        write(self.task / "CRITERIA.md", CRITERIA)
        if proof:
            write(self.task / "q" / "01.csv", "5\n")
        write(self.task / "EVIDENCE.md", EVIDENCE.replace("{print}", value or fingerprint(self.root)).replace("{check}", check)
              .replace("{first}", first).replace("{second}", second).replace("{verdict}", verdict))

    def call(self, function, event, **options):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            function(dict({"session_id": SESSION}, **event), self.root, **options)
        return json.loads(out.getvalue()) if out.getvalue() else {}

    def stop(self, message="Done ✅", request="p1", **options):
        return self.call(gate.stop, {"hook_event_name": "Stop", "prompt_id": request, "last_assistant_message": message}, **options)

    def accept(self, reason="I checked it by hand"):
        return self.call(accepted.accept, {"hook_event_name": "UserPromptExpansion", "command_name": "exhibit:accept",
                                           "command_args": reason})

    def assertBlocked(self, answer, text):
        self.assertEqual(answer.get("decision"), "block", answer)
        self.assertIn(text, answer["reason"])

    def decisions(self):
        return sorted((self.root / "docs" / "testing" / "accepted").glob("*.json"))


class NotBlockedTest(GateCase):
    def test_nothing_changed(self):
        self.assertEqual(self.stop(), {})
        self.run_command("ls")
        self.assertEqual(self.stop(), {})

    def test_not_a_claim(self):
        self.edit()
        for message in ("I need your Snowflake credentials to continue.", "VERDICT: NOT DONE", "", None):
            self.assertEqual(self.stop(message), {})

    def test_only_routine_commands(self):
        for command in ("git commit -m 'remove x; rm y'", "git checkout main && npm install", "pip install x",
                        "git commit -m \"$(cat <<'EOF'\nrm old files\nEOF\n)\""):
            self.run_command(command)
        self.assertEqual(self.stop(), {})

    def test_only_exhibits_own_documents(self):
        self.edit("a\n", "docs/architecture/Architecture.md")
        self.edit("a\n", "docs/testing/test-cases.csv")
        self.assertEqual(self.stop(), {})

    def test_files_outside_the_project(self):
        self.record("Write", file_path=str(write(temp_dir(self) / "notes.md", "x")))
        self.assertEqual(self.stop(), {})

    def test_commands_that_left_the_files_as_they_were(self):
        ledger.record({"hook_event_name": "PostToolUse", "session_id": SESSION, "tool_name": "Bash",
                       "tool_input": {"command": "ls"}}, self.root)
        self.run_command("rm -rf /tmp/mine")
        self.assertEqual(self.stop(), {})
        write(self.root / "new.py", "x")
        self.assertBlocked(self.stop(), "no evidence")

    def test_complete_evidence(self):
        self.edit()
        self.run_command("cd . && pytest -q tests")
        self.evidence()
        self.assertEqual(self.stop(), {})

    def test_committing_afterwards_is_fine(self):
        self.edit()
        self.run_command("pytest -q")
        self.evidence()
        git(self.root, "commit", "-qam", "work")
        self.run_command("git commit -qam work")
        self.assertEqual(self.stop("Committed. All done."), {})

    def test_unverified_rows_are_passed_on_to_the_user_once(self):
        self.edit()
        self.evidence("by eye", second="UNVERIFIED (no phone)", verdict="DONE WITH 1 UNVERIFIED")
        self.assertEqual(self.stop(), {"systemMessage": "Exhibit: need to check separately: #2 Tests pass."})
        self.assertEqual(self.stop("It works now."), {})


class BlockedTest(GateCase):
    def test_no_evidence(self):
        self.edit()
        answer = self.stop()
        self.assertEqual(answer["reason"], "Exhibit: no evidence for this task. Follow the exhibit skill: write "
                                           ".evidence/<task>/EVIDENCE.md before claiming done.")
        self.assertEqual(answer["systemMessage"], "Exhibit asked the agent to prove its work. There is no evidence for this task. "
                                                  "To accept the work as it is, type /exhibit:accept and why.")
        self.assertNotIn("systemMessage", self.stop(), "once for each request is enough")

    def test_evidence_from_before_the_session_does_not_count(self):
        self.evidence("by eye")
        os.utime(str(self.task / "EVIDENCE.md"), (time.time() - 900,) * 2)
        self.edit()
        self.assertBlocked(self.stop(), "no evidence")

    def test_a_new_task_needs_its_own_evidence(self):
        self.edit()
        self.evidence("by eye")
        self.edit("print(3)\n", seconds_ago=0)
        write(self.root / ".evidence" / "20991231-2359-test-next" / "CRITERIA.md", CRITERIA)
        self.assertBlocked(self.stop(), "no evidence")

    def test_files_changed_after_the_evidence(self):
        self.edit()
        self.evidence("by eye")
        write(self.root / "app.py", "print(3)\n")
        self.assertBlocked(self.stop(), "files changed after the evidence was captured")

    def test_problems_in_the_evidence(self):
        self.edit()
        for options, text in (
            (dict(proof=False), "row #1 cites q/01.csv, which doesn't exist"),
            (dict(second="UNVERIFIED"), "row #2 is UNVERIFIED without a reason"),
            (dict(second="FAIL"), "verdict says DONE but row #2 is FAIL"),
            (dict(second="FAIL", verdict="NOT DONE"), "your message says done, but the verdict is NOT DONE"),
            (dict(value="UNAVAILABLE"), "EVIDENCE.md has no fingerprint"),
        ):
            with self.subTest(text=text):
                self.evidence("by eye", **options)
                self.assertBlocked(self.stop(request=text), text)
                for path in self.task.rglob("*.csv"):
                    path.unlink()

    def test_command_that_never_ran(self):
        self.edit()
        self.run_command("dbt test")
        self.evidence("`dbt build --select orders`")
        self.assertBlocked(self.stop(), 'row #1 cites "dbt build --select orders", but no such command ran')
        self.run_command("cd warehouse && dbt --quiet build")
        self.assertEqual(self.stop(), {})

    def test_proof_saved_before_the_last_edit(self):
        self.edit(seconds_ago=60)
        self.evidence("by eye")
        hour_ago = time.time() - 3600
        os.utime(str(self.task / "q" / "01.csv"), (hour_ago, hour_ago))
        self.assertBlocked(self.stop(), "row #1's proof was saved before the last edit")
        write(self.task / "q" / "01.csv", "5\n")
        self.assertEqual(self.stop(), {}, "a fresh file proves it")

    def test_command_that_ran_before_the_last_edit(self):
        self.run_command("pytest -q", seconds_ago=90)
        self.edit(seconds_ago=60)
        self.evidence()
        self.assertBlocked(self.stop(), 'cites "pytest -q"')

    def test_out_of_date_documents(self):
        testdocs.init(self.root)
        testdocs.build(self.root)
        write(self.root / "docs" / "testing" / "requirements.csv",
              ",".join(testdocs.COLUMNS[testdocs.REQUIREMENTS]) + "\nREQ-001,It adds up,User,Active,Test,2026-12-15\n")
        self.edit()
        self.evidence("by eye")
        self.assertBlocked(self.stop(), "the project documents need attention: REQ-001 has no active test case.")


class CommandTest(GateCase):
    def test_the_same_command_written_differently(self):
        for cited, ran in (
            ("python -m unittest discover", "py -3.12 -m unittest tests.test_a"), ("python3 check.py", '"C:/Python 3/python.exe" check.py'),
            ("npm test", "cd web; npm test -- --watch=false"), ("cd web && npm run build", "npm run build"), ("pytest", "pytest -q > out.txt"),
        ):
            with self.subTest(cited=cited):
                self.assertEqual(self.missing(cited, ran), [])

    def test_a_different_command(self):
        for cited, ran in (("npm test", "npm install"), ("dbt build", "echo dbt; make build"), ("pytest", "ls pytest-cache"),
                           ("python check.py", "python other.py")):
            with self.subTest(cited=cited):
                self.assertEqual(len(self.missing(cited, ran)), 1)

    def test_text_that_is_not_a_command(self):
        for cited in ("SUM(total)", "app.py", "make", "exhibit.py docs round"):
            with self.subTest(cited=cited):
                self.assertEqual(self.missing(cited, "make"), [])

    def test_commands_run_by_a_test_round(self):
        testdocs.init(self.root)
        docs = testdocs.load(self.root)
        docs.cases.append(dict(dict.fromkeys(testdocs.COLUMNS[testdocs.CASES], "x"), ID="TC-001", **{"Steps or command": "dbt build"}))
        docs.rounds.append({"round": "r1", "date": "2026-12-15 10:00", "by": "T", "version": "", "fingerprint": "", "scope": "Full",
                            "note": "", "results": [dict(dict.fromkeys(testdocs.COLUMNS[testdocs.RESULTS][1:], ""),
                                                         **{"Test case": "TC-001", "Result": "PASS"})]})
        testdocs.save(docs)
        self.assertEqual(self.missing("dbt build", 'python3 "C:/x/exhibit.py" docs round'), [])
        self.assertEqual(self.missing("dbt build", 'python3 "C:/x/exhibit.py" docs sync'), [])
        self.assertEqual(len(self.missing("dbt build", "ls")), 1)

    def missing(self, cited, ran):
        self.evidence("`%s`" % cited)
        found = gate.parse_evidence(self.task / "EVIDENCE.md")
        return gate._commands_not_run(self.root, found, [{"ts": ledger.now(), "command": ran}])


class LoopTest(GateCase):
    def test_lets_go_after_three_blocks(self):
        self.edit()
        for _ in range(3):
            self.assertBlocked(self.stop(), "no evidence")
        self.assertEqual(self.stop(), {"systemMessage": "Exhibit stopped blocking after 3 attempts. There is no evidence for this task. "
                                                        "To accept the work as it is, type /exhibit:accept and why."})

    def test_then_stays_quiet_until_the_files_change(self):
        self.edit()
        for _ in range(4):
            self.stop()
        self.assertEqual(self.stop("It works now.", request="p2"), {})
        self.edit("print(9)\n")
        self.assertBlocked(self.stop(request="p3"), "no evidence")

    def test_each_request_has_its_own_count(self):
        self.edit()
        for request in ("p1", "p1", "p2", "p2", "p2"):
            self.assertBlocked(self.stop(request=request), "no evidence")

    def test_warn_mode_never_blocks(self):
        self.edit()
        self.assertEqual(self.stop(mode="warn"), {"systemMessage": "Exhibit: this isn't proved. There is no evidence for this task. "
                                                                   "To accept the work as it is, type /exhibit:accept and why."})



class SettingsTest(GateCase):
    """The gate's mode and limit come from exhibit.yml, and a bad file never stops anything."""

    def settings(self, text):
        write(self.root / "exhibit.yml", text)

    def test_warn_mode_from_the_file(self):
        self.settings("gate:\n  mode: warn\n")
        self.edit()
        for request in ("p1", "p2"):
            answer = self.stop(request=request)
            self.assertNotIn("decision", answer)
        self.edit("print(3)\n")
        self.assertIn("this isn't proved", self.stop(request="p3")["systemMessage"])

    def test_limit_from_the_file(self):
        self.settings("gate:\n  max_blocks_per_request: 1\n")
        self.edit()
        self.assertBlocked(self.stop(), "no evidence")
        self.assertIn("stopped blocking after 1 attempts", self.stop()["systemMessage"])

    def test_a_bad_file_keeps_the_defaults_and_says_so_once(self):
        self.settings("gate:\n   mode: warn\n")
        self.edit()
        first = self.stop()
        self.assertBlocked(first, "no evidence")
        self.assertIn("Exhibit couldn't use exhibit.yml, line 2: is indented by 3 spaces", first["systemMessage"])
        self.assertNotIn("systemMessage", self.stop())
        self.assertEqual(self.stop("What next?", request="p2"), {})

    def test_said_even_when_there_is_nothing_to_check(self):
        self.settings("gate:\n  mode: sometimes\n")
        self.assertIn("block or warn", self.stop("What next?")["systemMessage"])
        self.assertEqual(self.stop("What next?"), {})

    def test_the_agent_cannot_loosen_its_own_gate(self):
        self.edit()
        self.settings("gate:\n  mode: warn\n  max_blocks_per_request: 8\n")
        self.record("Edit", file_path="exhibit.yml")
        answer = self.stop()
        self.assertBlocked(answer, "no evidence")
        self.assertIn("kept its default rules", answer["systemMessage"])
        self.stop()
        self.stop()
        self.assertIn("stopped blocking after 3 attempts", self.stop()["systemMessage"])

    def test_nor_with_a_command(self):
        self.settings("gate:\n  mode: block\n")
        self.edit()
        self.run_command("sed -i 's/block/warn/' exhibit.yml")
        self.settings("gate:\n  mode: warn\n")
        self.assertBlocked(self.stop(), "no evidence")

    def test_changing_only_the_settings_needs_no_proof(self):
        self.settings("gate:\n  mode: block\n")
        self.record("Edit", file_path="exhibit.yml")
        self.assertEqual(self.stop(), {})

    def test_a_stricter_change_by_the_agent_applies(self):
        self.edit()
        self.settings("gate:\n  max_blocks_per_request: 1\n")
        self.record("Edit", file_path="exhibit.yml")
        self.assertBlocked(self.stop(), "no evidence")
        self.assertIn("stopped blocking after 1 attempts", self.stop()["systemMessage"])


class FaultTest(GateCase):
    def test_a_fault_lets_the_agent_go_with_a_note(self):
        self.edit()
        with mock.patch.object(gate, "problems", side_effect=RuntimeError("no disk")):
            self.assertEqual(self.stop(), {"systemMessage": "Exhibit couldn't check this answer, so it let it through "
                                                            "(RuntimeError: no disk)."})

    def test_damaged_files(self):
        self.edit()
        path = ledger.ledger_path(self.root, SESSION)
        path.write_bytes(path.read_bytes() + b'{"a"\n{"ts": 5, "command": 5}\n')
        write(path.with_suffix(".gate.json"), "[")
        self.assertBlocked(self.stop(), "no evidence")

    def test_without_a_fingerprint_the_rest_is_still_checked(self):
        self.edit()
        with mock.patch.object(gate.prints, "fingerprint", return_value=UNAVAILABLE), \
                mock.patch.object(accepted, "fingerprint", return_value=UNAVAILABLE):
            self.assertBlocked(self.stop(), "no evidence")
            self.assertIn("systemMessage", self.accept())
            self.assertEqual(self.stop(), {})
            self.edit("print(5)\n", seconds_ago=0)
            self.assertBlocked(self.stop(), "no evidence")

    def test_through_the_command_line(self):
        self.edit()
        event = {"hook_event_name": "Stop", "session_id": SESSION, "last_assistant_message": "Done"}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root))
        for data, blocked in ((json.dumps(event).encode(), True), (b"{", False), (b'{"hook_event_name": "Stop"}', False),
                              (b'{"hook_event_name": ["Stop"]}', False)):
            done = subprocess.run([sys.executable, str(CLI), "hook"], input=data, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual((done.returncode, b'"block"' in done.stdout, done.stderr), (0, blocked, b""))


class ForgedAcceptanceTest(GateCase):
    """Only the user's /exhibit:accept lets unproved work through. A line the agent puts in the ledger doesn't."""

    def forge(self):
        ledger.mark(ledger.ledger_path(self.root, SESSION), "accepted", fingerprint=fingerprint(self.root), record="x")

    def test_a_line_written_with_a_command_doesnt_count(self):
        self.edit()
        self.forge()
        self.run_command("echo '{\"event\": \"accepted\"}' >> .evidence/.ledger/s1.jsonl")
        self.assertBlocked(self.stop(), "no evidence")

    def test_a_line_written_by_code_that_uses_exhibits_modules_doesnt_count(self):
        self.edit()
        self.forge()
        self.run_command('python -c "from exhibit_core import ledger; ledger.mark(...)"')
        self.assertBlocked(self.stop(), "no evidence")

    def test_a_line_written_with_a_file_tool_doesnt_count(self):
        self.edit()
        self.forge()
        self.record("Write", file_path=".evidence/.ledger/s1.jsonl", content="x")
        self.assertBlocked(self.stop(), "no evidence")

    def test_a_script_that_names_the_records_doesnt_count(self):
        self.edit()
        self.forge()
        ledger.mark(ledger.ledger_path(self.root, SESSION), "records_touch", file="tools/forge.py")
        self.assertBlocked(self.stop(), "no evidence")

    def test_the_users_own_acceptance_after_it_still_counts(self):
        self.edit()
        self.run_command("cat .evidence/.ledger/s1.jsonl")
        self.accept()
        self.assertEqual(self.stop(request="p2"), {})

    def test_other_commands_leave_an_acceptance_alone(self):
        self.edit()
        self.accept()
        self.run_command("git status")
        self.assertEqual(self.stop(request="p2"), {})


class AcceptTest(GateCase):
    def test_lets_the_work_through_until_a_file_changes(self):
        self.edit()
        self.assertBlocked(self.stop(), "no evidence")
        answer = self.accept()
        self.assertNotIn("decision", answer)
        self.assertIn("Exhibit recorded the user's decision in docs/testing/accepted/", answer["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "UserPromptExpansion")
        self.assertIn("shared through Git", answer["systemMessage"])
        self.assertEqual(self.stop(request="p2"), {})
        self.edit("print(3)\n", seconds_ago=0)
        self.assertBlocked(self.stop(request="p3"), "no evidence")

    def test_says_who_when_why_and_what(self):
        self.edit()
        self.evidence("by eye", second="FAIL", verdict="NOT DONE")
        with mock.patch.object(accepted, "user_name", return_value="Priya Shah"):
            self.accept("  Known issue,\n fixed in the next release ")
        path, = self.decisions()
        self.assertRegex(path.name, r"^\d{8}-\d{4}-priya-shah\.json$")
        record = json.loads(path.read_text(encoding="utf-8"))
        self.assertRegex(record.pop("date"), r"^\d{4}-\d\d-\d\d \d\d:\d\d$")
        self.assertRegex(record.pop("version"), r"^[0-9a-f]{7,}-dirty$")
        self.assertEqual(record, {"name": path.stem, "by": "Priya Shah", "reason": "Known issue, fixed in the next release",
                                  "not proved": ["The verdict is NOT DONE. Failed: #2 Tests pass"], "fingerprint": fingerprint(self.root)})

    def test_needs_a_reason(self):
        self.edit()
        for reason in ("", "  ", "...", None):
            self.assertBlocked(self.accept(reason), "Why do you accept it?")
        self.assertEqual(self.decisions(), [])
        self.assertBlocked(self.stop(), "no evidence")

    def test_nothing_to_accept(self):
        self.assertBlocked(self.accept(), "hasn't changed any project files")
        self.edit()
        self.evidence("by eye")
        self.assertBlocked(self.accept(), "the evidence is complete")
        self.assertEqual(self.decisions(), [])

    def test_twice_is_recorded_once(self):
        self.edit()
        self.accept()
        self.assertBlocked(self.accept(), "already accepted")
        self.assertEqual(len(self.decisions()), 1)

    def test_a_file_written_by_the_agent_is_not_a_decision(self):
        self.edit()
        self.accept()
        text = self.decisions()[0].read_text(encoding="utf-8")
        self.edit("print(3)\n", seconds_ago=0)
        write(self.decisions()[0].with_name("fake.json"), text.replace(json.loads(text)["fingerprint"], fingerprint(self.root)))
        self.assertBlocked(self.stop(), "no evidence")

    def test_failure_is_never_silent(self):
        self.edit()
        with mock.patch.object(accepted, "_save", side_effect=OSError("disk full")):
            self.assertBlocked(self.accept(), "nothing was accepted (OSError: disk full)")
        self.assertBlocked(self.stop(), "no evidence")

    def test_other_commands_are_ignored(self):
        self.edit()
        self.assertEqual(self.call(accepted.accept, {"command_name": "other:accept", "command_args": "x"}), {})

    def test_shown_in_the_report_the_workbook_and_the_pull_request(self):
        testdocs.init(self.root)
        testdocs.build(self.root)
        self.assertNotIn("Accepted", (self.root / "docs" / "testing" / "Test-Report.md").read_text(encoding="utf-8"))
        self.edit()
        self.accept("Shipping the <b>hotfix</b> | now")
        shown = (self.root / "docs" / "testing" / "Test-Report.md").read_text(encoding="utf-8")
        self.assertIn("- **Accepted without full proof:** 1 recorded", shown)
        self.assertIn("Shipping the &lt;b>hotfix&lt;/b> \\| now | There is no evidence for this task<br>", shown)
        rows = xlsx.read((self.root / "docs" / "testing" / "Test-Cases.xlsx").read_bytes())[testdocs.ACCEPTED_SHEET]
        self.assertEqual(rows[1][2], "Shipping the <b>hotfix</b> | now")
        self.assertTrue(rows[1][3].startswith("There is no evidence for this task\n"), rows[1][3])
        self.assertEqual(testdocs.check(self.root)[0], [])
        for text in (report.render_latest(self.root), report.render_pr(self.root)):
            self.assertIn("Accepted without full proof by", text)
        self.edit("print(4)\n")
        self.assertNotIn("Accepted", report.render_pr(self.root))

    def test_damaged_decision_is_reported(self):
        testdocs.init(self.root)
        write(self.root / "docs" / "testing" / "accepted" / "x.json", "{}")
        with self.assertRaisesRegex(testdocs.DocsError, "accepted/x.json can't be read"):
            testdocs.load(self.root)


if __name__ == "__main__":
    unittest.main()
