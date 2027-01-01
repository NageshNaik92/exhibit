import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.helpers import CLI, ROOT, temp_dir, temp_repo, write

from exhibit_core import accepted, ledger
from exhibit_core.fingerprint import fingerprint

FIXTURES = ROOT / "tests" / "fixtures" / "hooks"
HOOKS = ROOT / "hooks" / "claude-code.json"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fixture(name, **changes):
    event = json.loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))
    return dict(event, **changes)


class LineTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)

    def line(self, name, **changes):
        return ledger.describe(fixture(name, **changes), self.root)

    def test_command(self):
        line = self.line("posttooluse_bash")
        self.assertRegex(line.pop("ts"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d$")
        self.assertEqual(line, {
            "v": 1, "session": "abc123", "tool": "Bash", "command": "dbt build --select fct_orders+", "exit_code": 0,
            "stdout_sha256": sha("Done. PASS=4"), "stderr_sha256": sha("warn"), "output_bytes": 16, "changes_files": True})

    def test_failed_command_keeps_its_exit_code(self):
        line = self.line("posttoolusefailure_bash")
        self.assertEqual((line["command"], line["exit_code"], line["changes_files"]), ("npm test", 3, False))
        self.assertIsNone(self.line("posttoolusefailure_bash", error="Command timed out")["exit_code"])

    def test_exit_code_is_left_out_when_it_is_not_known(self):
        line = self.line("posttooluse_bash_background")
        self.assertEqual((line["exit_code"], line["background"]), (None, True))
        for extra in ({"interrupted": True}, {"returnCodeInterpretation": "No matches found"}):
            self.assertIsNone(self.line("posttooluse_bash", tool_response=dict(stdout="", stderr="", **extra))["exit_code"])

    def test_long_command_is_shortened(self):
        self.assertEqual(len(self.line("posttooluse_bash", tool_input={"command": "x" * 5000})["command"]), 2000)

    def test_files(self):
        write(self.root / "models" / "orders.sql", "select 1\n")
        for name, path, content in (
            ("posttooluse_write", "models/orders.sql", sha("select 1\n")),
            ("posttooluse_edit", "app.py", sha("print(1)\n")),
            ("posttooluse_notebook", "n.ipynb", None),
        ):
            line = self.line(name)
            self.assertEqual((line["file_path"], line["post_sha256"], line["changes_files"]), (path, content, True))
        full = str(self.root / "models" / "orders.sql")
        self.assertEqual(self.line("posttooluse_write", tool_input={"file_path": full})["file_path"], "models/orders.sql")

    def test_file_outside_the_project_is_not_a_change_to_it(self):
        path = write(temp_dir(self) / "notes.md", "x")
        line = self.line("posttooluse_write", tool_input={"file_path": str(path)})
        self.assertEqual((line["file_path"], line["changes_files"]), (path.as_posix(), False))

    def test_nothing_to_record(self):
        evidence = self.line("posttooluse_write_evidence")
        self.assertEqual((evidence["changes_files"], evidence["evidence"]), (False, True), "not work, but not nothing")
        self.assertIsNone(self.line("posttoolusefailure_edit"))
        for event in ({}, {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": {"command": 5}}, {"tool_name": "Read"},
                      {"tool_name": "Edit", "tool_input": []}, {"tool_name": ["Bash"]}):
            self.assertIsNone(ledger.describe(event, self.root), event)

    def test_subagent_is_named(self):
        self.assertEqual(self.line("posttooluse_bash", agent_id="def456")["agent"], "def456")


class ChangesFilesTest(unittest.TestCase):
    def test_changes(self):
        for command in (
            "dbt run", "cd x && dbt --quiet build", "git commit -m 'x'", "git -C repo merge a", "sed -i 's/a/b/' x", "rm -rf build",
            "sudo rm x", "mv a b", "a; cp b c", "npm install", "npm run build", "pip install x", "python -m pip install x",
            "py -3 -m pip install x", "echo hi > out.txt", "cat >> 'a b.txt' <<'E'\nx\nE", "if true; then rm x; fi",
            "Set-Content a.txt hi", "Get-Date | Out-File x.txt",
        ):
            self.assertTrue(ledger.changes_files(command), command)

    def test_reads(self):
        for command in (
            "dbt test", "dbt show --inline 'select 1'", "git status", "git log --oneline", "git diff", "git stash list", "sed -n 1,5p x",
            "grep rm x", "docker run --rm img", "echo 'rm -rf x'", "ls 2>/dev/null", "pytest > /dev/null 2>&1", "npm test",
            "python -c 'print(1 > 0)'", 'awk "$1 > 3" x', "python x.py > .evidence/a/logs/x.log", 'ls > "$T/x"',
            "python - <<'E'\nrm = 1 > 0\nrm x\nE", "cat <<E | wc -l\na > b\nE", "grep -r 'a -> b' .", "",
        ):
            self.assertFalse(ledger.changes_files(command), command)

    def test_output_outside_the_project_is_not_a_change(self):
        root, other = temp_dir(self), temp_dir(self)
        self.assertFalse(ledger.changes_files('ls > "%s/x"' % other.as_posix(), root))
        self.assertTrue(ledger.changes_files('ls > "%s/x"' % root.as_posix(), root))


class FileTest(unittest.TestCase):
    def test_folder_stays_out_of_git(self):
        root = temp_repo(self)
        ledger.append(ledger.ledger_path(root, "s"), {"a": 1})
        shown = subprocess.run(["git", "status", "--short"], cwd=str(root), stdout=subprocess.PIPE).stdout
        self.assertEqual(shown, b"")

    def test_session_cannot_leave_the_folder(self):
        root = temp_dir(self)
        for session in ("../../x", "a/b", "C:\\x", None, 5):
            self.assertEqual(ledger.ledger_path(root, session).parent, root / ".evidence" / ".ledger")

    def test_read_skips_damaged_lines(self):
        path = write(temp_dir(self) / "a.jsonl", b'{"a": 1}\n{"a"\n\n\xff\n[1]\n{"a": 2}')
        self.assertEqual(ledger.read(path), [{"a": 1}, {"a": 2}])
        self.assertEqual(ledger.read(path.parent / "none"), [])

    def test_writing_at_the_same_time_loses_nothing(self):
        path = temp_dir(self) / ".ledger" / "s.jsonl"
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; from exhibit_core import ledger\n"
                "for i in range(100): ledger.append(Path(sys.argv[2]), {'who': sys.argv[3], 'i': i, 'text': 'é' * (i * 20)})")
        running = [subprocess.Popen([sys.executable, "-c", code, str(ROOT / "scripts"), str(path), str(n)]) for n in range(5)]
        self.assertEqual([p.wait(60) for p in running], [0] * 5)
        lines = ledger.read(path)
        self.assertEqual(len(path.read_bytes().splitlines()), 500)
        self.assertEqual({(line["who"], line["i"]) for line in lines}, {(str(n), i) for n in range(5) for i in range(100)})

    def test_is_fast(self):
        """CPU time, not the clock: other tests running at the same time mustn't make it fail. A Bash event starts no
        other program, so this process's time is all of it."""
        root = temp_repo(self)
        start = time.process_time()
        for _ in range(200):
            ledger.append(ledger.ledger_path(root, "s"), ledger.describe(fixture("posttooluse_bash"), root))
        self.assertLess(time.process_time() - start, 5)


class StartTest(unittest.TestCase):
    def test_the_starting_state_is_noted_once(self):
        root = temp_repo(self)
        event = fixture("posttooluse_bash", tool_input={"command": "ls"})
        ledger.record(event, root)
        ledger.record(event, root)
        lines = ledger.read(ledger.ledger_path(root, "abc123"))
        self.assertEqual([line.get("event") for line in lines], [None, "start", None])
        self.assertEqual(lines[1]["fingerprint"], fingerprint(root))

    def test_not_after_something_changed(self):
        root = temp_repo(self)
        ledger.record(fixture("posttooluse_bash", tool_input={"command": "rm app.py"}), root)
        self.assertEqual(len(ledger.read(ledger.ledger_path(root, "abc123"))), 1)


class HookTest(unittest.TestCase):
    """Run the hook the way Claude Code does."""

    def setUp(self):
        self.root = temp_repo(self)
        self.plugin = temp_dir(self) / "with space"
        for name in ("scripts", "hooks", ".claude-plugin"):
            shutil.copytree(str(ROOT / name), str(self.plugin / name), ignore=shutil.ignore_patterns("__pycache__"))
        self.command = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]["PostToolUse"][0]["hooks"][0]["command"]

    def run_hook(self, shell, data, path=None):
        plugin = self.plugin.as_posix()
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=plugin, CLAUDE_PROJECT_DIR=str(self.root))
        if path is not None:
            env["PATH"] = path
        data = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        return subprocess.run(shell + [self.command.replace("${CLAUDE_PLUGIN_ROOT}", plugin)], input=data, env=env,
                              cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)

    def lines(self):
        return [line for line in ledger.read(ledger.ledger_path(self.root, "abc123")) if "tool" in line]

    def shells(self):
        found = []
        if shutil.which("sh"):
            found.append([shutil.which("sh"), "-c"])
        for name in ("powershell", "pwsh"):
            if os.name == "nt" and shutil.which(name):
                found.append([shutil.which(name), "-NoProfile", "-NonInteractive", "-Command"])
        return found

    def test_records_from_every_shell(self):
        shells = self.shells()
        self.assertTrue(shells)
        for count, shell in enumerate(shells, 1):
            with self.subTest(shell=shell[0]):
                done = self.run_hook(shell, fixture("posttooluse_bash", tool_input={"command": "echo é"}))
                self.assertEqual((done.returncode, done.stdout), (0, b""), done.stderr)
                self.assertEqual([line["command"] for line in self.lines()], ["echo é"] * count)

    def test_the_reminder_answers_before_the_edit_in_every_shell(self):
        self.command = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        for n, shell in enumerate(self.shells()):
            with self.subTest(shell=shell[0]):
                event = {"hook_event_name": "PreToolUse", "session_id": "s%d" % n, "tool_name": "Edit",
                         "tool_input": {"file_path": "a.py"}}
                done = self.run_hook(shell, event)
                self.assertEqual(done.returncode, 0, done.stderr)  # without Git Bash, any other exit blocks the edit
                self.assertEqual(json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
                again = self.run_hook(shell, event)
                self.assertEqual((again.returncode, again.stdout), (0, b""), "once")

    def test_bad_input_and_crashes_are_silent(self):
        for shell in self.shells():
            for data in (b"", b"not json", b'{"tool_name": "Bash"}', b'{"hook_event_name": "PostToolUse", "tool_name": "Bash"}'):
                done = self.run_hook(shell, data)
                self.assertEqual((done.returncode, done.stdout), (0, b""))
        self.assertEqual(self.lines(), [])
        write(self.root / ".evidence", "a file where the folder should be")
        for shell in self.shells():
            done = self.run_hook(shell, fixture("posttooluse_bash"))
            self.assertEqual((done.returncode, done.stdout), (0, b""))
            self.assertIn(b"exhibit: hook skipped", done.stderr)

    def test_broken_plugin_is_silent(self):
        write(self.plugin / "scripts" / "exhibit_core" / "ledger.py", "raise RuntimeError('broken')\n")
        for shell in self.shells():
            self.assertEqual(self.run_hook(shell, fixture("posttooluse_bash")).returncode, 0)

    @unittest.skipUnless(shutil.which("sh"), "no sh")
    def test_skips_a_python_that_is_only_a_placeholder(self):
        tools = temp_dir(self)
        write(tools / "python3", "#!/bin/sh\necho 'Python was not found' >&2\nexit 49\n").chmod(0o755)
        write(tools / "python", '#!/bin/sh\nexec "%s" "$@"\n' % sys.executable.replace("\\", "/")).chmod(0o755)
        done = self.run_hook([shutil.which("sh"), "-c"], fixture("posttooluse_bash"),
                             str(tools) + os.pathsep + os.environ["PATH"])
        self.assertEqual((done.returncode, done.stdout, len(self.lines())), (0, b"", 1), done.stderr)

    @unittest.skipUnless(shutil.which("sh"), "no sh")
    def test_several_pythons_record_it_once(self):
        tools = temp_dir(self)
        for name in ("python3", "python", "py"):
            write(tools / name, '#!/bin/sh\nexec "%s" "$@"\n' % sys.executable.replace("\\", "/")).chmod(0o755)
        done = self.run_hook([shutil.which("sh"), "-c"], fixture("posttooluse_bash"), str(tools) + os.pathsep + os.environ["PATH"])
        self.assertEqual((done.returncode, done.stdout, len(self.lines())), (0, b"", 1), done.stderr)

    def test_no_python_at_all_is_silent(self):
        for shell in self.shells():
            done = self.run_hook(shell, fixture("posttooluse_bash"), str(temp_dir(self)))
            self.assertEqual((done.returncode, done.stdout), (0, b""))

    def test_command_line(self):
        done = subprocess.run([sys.executable, str(CLI), "hook"], input=b"{", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))


class RegistrationTest(unittest.TestCase):
    def manifest(self, folder):
        return json.loads((ROOT / folder / "plugin.json").read_text(encoding="utf-8"))

    def test_every_recorded_tool_is_matched(self):
        hooks = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(set(hooks["PostToolUse"][0]["matcher"].split("|")), set(ledger.COMMAND_TOOLS + ledger.FILE_TOOLS))
        self.assertEqual(set(hooks["PostToolUseFailure"][0]["matcher"].split("|")), set(ledger.COMMAND_TOOLS))
        self.assertTrue(hooks["PostToolUse"][0]["hooks"][0]["async"], "the agent shouldn't wait for the ledger")
        self.assertNotIn("async", hooks["PostToolUseFailure"][0]["hooks"][0], "only a hook that's waited for can stop a loop")

    def test_the_reminder_runs_before_file_edits_only(self):
        hook = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(set(hook[0]["matcher"].split("|")), set(ledger.FILE_TOOLS))
        self.assertNotIn("async", hook[0]["hooks"][0], "it has to answer before the edit")
        self.assertLessEqual(hook[0]["hooks"][0]["timeout"], 10)
        script = '"${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py"'
        self.assertEqual(hook[0]["hooks"][0]["command"], "; ".join(
            ["py -3 %s hook" % script, "python3 %s hook" % script, "python %s hook" % script, "exit 0"]),
            "the Windows launcher first, since it runs before every edit; only ; because Windows PowerShell 5.1, "
            "which runs hooks when there's no Git Bash, refuses || and a failed PreToolUse hook there blocks the edit")

    def test_the_gate_and_the_override_are_waited_for(self):
        hooks = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(hooks["UserPromptExpansion"][0]["matcher"], accepted.COMMAND)
        for name in ("Stop", "UserPromptExpansion"):
            self.assertNotIn("async", hooks[name][0]["hooks"][0], name)
        self.assertEqual(len({event[0]["hooks"][0]["command"] for name, event in hooks.items() if name != "PreToolUse"}), 1)

    def test_only_the_user_can_accept(self):
        text = (ROOT / "commands" / "accept.md").read_text(encoding="utf-8")
        self.assertIn("\ndisable-model-invocation: true\n", text.split("---")[1])

    def test_only_claude_code_is_pointed_to_the_hooks(self):
        self.assertEqual(self.manifest(".claude-plugin")["hooks"], "./hooks/claude-code.json")
        self.assertNotIn("hooks", self.manifest(".cursor-plugin"))
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists(), "other agents load this name by default")

    def test_commands_use_only_the_plugins_own_path(self):
        for event in json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"].values():
            command = event[0]["hooks"][0]["command"]
            self.assertNotRegex(command.replace('"${CLAUDE_PLUGIN_ROOT}/scripts/exhibit.py"', ""), r"[$`*(){}]|-c\b")



class StaleNoteTest(unittest.TestCase):
    """After the evidence is written, the first edit to the project tells the agent once that it's out of date."""

    def setUp(self):
        self.root = temp_repo(self)
        self.path = ledger.ledger_path(self.root, "s1")
        line = {"v": 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S.000+00:00", time.gmtime(time.time() - 120)), "event": "start"}
        write(self.path, json.dumps(line) + "\n")
        self.evidence = write(self.root / ".evidence" / "20261217-0930-t-x" / "EVIDENCE.md", "# E\n")
        old = time.time() - 60
        os.utime(str(self.evidence), (old, old))

    def edit(self, name="app.py"):
        event = {"hook_event_name": "PostToolUse", "session_id": "s1", "tool_name": "Edit", "tool_input": {"file_path": name}}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            ledger.record(event, self.root)
        return out.getvalue()

    def test_told_once(self):
        said = json.loads(self.edit())
        context = said["hookSpecificOutput"]["additionalContext"]
        self.assertIn("you changed app.py after writing 20261217-0930-t-x/EVIDENCE.md", context)
        self.assertNotIn("systemMessage", said)
        self.assertEqual(self.edit(), "")

    def test_not_for_exhibits_own_files_or_older_evidence(self):
        self.assertEqual(self.edit("docs/testing/test-cases.csv"), "")
        before = time.time() - 600
        os.utime(str(self.evidence), (before, before))
        self.assertNotIn("out of date", self.edit(), "evidence from before this session")


class CriteriaFirstTest(unittest.TestCase):
    """The session's first edit to the project, with no task open, tells the agent once to write criteria first."""

    def setUp(self):
        self.root = temp_repo(self)
        self.evidence = self.root / ".evidence"

    def edit(self, name="app.py", session="s1"):
        event = {"hook_event_name": "PostToolUse", "session_id": session, "tool_name": "Write", "tool_input": {"file_path": name}}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            said = ledger.record(event, self.root)
        self.assertEqual(said, bool(out.getvalue()))
        return out.getvalue()

    def test_told_once_at_the_first_edit(self):
        said = json.loads(self.edit())
        self.assertIn("you changed app.py before writing this task's criteria", said["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("systemMessage", said, "for the agent only")
        self.assertEqual([self.edit(), self.edit("b.py")], ["", ""])
        self.assertIn("criteria", self.edit(session="s2"), "once in each session")

    def test_not_for_exhibits_own_files(self):
        self.assertEqual(self.edit(".evidence/20261221-0900-x/CRITERIA.md"), "")
        self.assertEqual(self.edit("docs/testing/test-cases.csv"), "")
        self.assertIn("criteria", self.edit(), "the first edit to the project itself")

    def test_not_with_a_task_open(self):
        write(self.evidence / "20261201-0900-going" / "CRITERIA.md", "# C\n")
        self.assertEqual(self.edit(), "", "criteria without evidence: the task is still going")

    def test_a_finished_task_from_before_is_not_open(self):
        old = self.evidence / "20261201-0900-done"
        write(old / "CRITERIA.md", "# C\n")
        write(old / "EVIDENCE.md", "# E\n")
        self.assertIn("criteria", self.edit())

    def test_a_task_started_in_this_session_is_open_even_when_finished(self):
        self.edit("notes/a.txt", session="s0")  # nothing to do with this session
        folder = self.evidence / time.strftime("%Y%m%d-%H%M-new")
        write(folder / "CRITERIA.md", "# C\n")
        write(folder / "EVIDENCE.md", "# E\n")
        event = {"hook_event_name": "PostToolUse", "session_id": "s1", "tool_name": "Bash", "tool_input": {"command": "ls"},
                 "tool_response": {"stdout": ""}}
        ledger.record(event, self.root)
        self.assertEqual(self.edit(), "")


class BeforeEditTest(unittest.TestCase):
    """Before the session's first edit to the project, with no task open, the agent is told once, before the edit lands."""

    def setUp(self):
        self.root = temp_repo(self)
        self.evidence = self.root / ".evidence"

    def before(self, name="app.py", session="s1", tool="Edit"):
        event = {"hook_event_name": "PreToolUse", "session_id": session, "tool_name": tool, "tool_input": {"file_path": name}}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            ledger.before_edit(event, self.root)
        return out.getvalue()

    def after(self, name="app.py", session="s1"):
        event = {"hook_event_name": "PostToolUse", "session_id": session, "tool_name": "Edit", "tool_input": {"file_path": name}}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            ledger.record(event, self.root)
        return out.getvalue()

    def test_the_first_edit_is_refused_once_with_the_fix(self):
        said = json.loads(self.before())["hookSpecificOutput"]
        self.assertEqual((said["hookEventName"], said["permissionDecision"]), ("PreToolUse", "deny"))
        self.assertIn("first edit to the project (app.py), and no task is open", said["permissionDecisionReason"])
        self.assertIn("start the task and write CRITERIA.md, then make the edit again", said["permissionDecisionReason"])
        self.assertNotIn("once", said["permissionDecisionReason"], "a live agent read 'once per session' as leave to retry")
        self.assertEqual([self.before(), self.before("b.py"), self.after()], ["", "", ""], "once, and not again after")
        self.assertIn("deny", self.before(session="s2"), "once in each session")

    def test_warn_mode_only_notes_it(self):
        write(self.root / "exhibit.yml", "gate:\n  mode: warn\n  max_blocks_per_request: 3\n")
        said = json.loads(self.before())["hookSpecificOutput"]
        self.assertNotIn("permissionDecision", said)
        self.assertIn("Before your next edit, load the exhibit skill", said["additionalContext"])

    def test_silent_for_task_files_other_places_and_ignored_files(self):
        write(self.root / ".gitignore", "scratch/\n")
        outside = str(temp_dir(self) / "notes.md")
        for name in (".evidence/20261221-0900-x/CRITERIA.md", "docs/testing/test-cases.csv", outside, "scratch/a.txt"):
            self.assertEqual(self.before(name), "", name)
        self.assertEqual(self.before(tool="Write", name=""), "")
        self.assertIn("deny", self.before(), "the first edit to the project itself")

    def test_silent_with_a_task_open(self):
        write(self.evidence / "20261201-0900-going" / "CRITERIA.md", "# C\n")
        self.assertEqual(self.before(), "", "criteria without evidence: the task is still going")

    def test_a_finished_task_from_before_is_not_open_even_before_anything_is_recorded(self):
        old = self.evidence / "20261201-0900-done"
        write(old / "CRITERIA.md", "# C\n")
        write(old / "EVIDENCE.md", "# E\n")
        self.assertFalse(ledger.ledger_path(self.root, "s1").exists())
        self.assertIn("deny", self.before())

    def test_a_notebook_counts_as_an_edit(self):
        event = {"hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": "NotebookEdit",
                 "tool_input": {"notebook_path": "a.ipynb"}}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            ledger.before_edit(event, self.root)
        self.assertIn("(a.ipynb)", out.getvalue())


class RecordsGuardTest(unittest.TestCase):
    """Only Exhibit writes its records: the ledger, which the stop gate trusts, and the user's decisions."""

    def setUp(self):
        self.root = temp_repo(self)

    def before(self, name, tool="Write", **given):
        event = {"hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": tool,
                 "tool_input": dict({"file_path": name}, **given)}
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            ledger.before_edit(event, self.root)
        return out.getvalue()

    def lines(self):
        return ledger.read(ledger.ledger_path(self.root, "s1"))

    def test_an_edit_to_the_ledger_or_a_decision_is_refused_in_every_mode(self):
        for mode in ("block", "warn"):
            write(self.root / "exhibit.yml", "gate:\n  mode: %s\n  max_blocks_per_request: 3\n" % mode)
            for name in (".evidence/.ledger/s1.jsonl", "docs/testing/accepted/20270101-1200-x.json", ".evidence/.ledger"):
                with self.subTest(mode=mode, name=name):
                    said = json.loads(self.before(name, content="{}"))["hookSpecificOutput"]
                    self.assertEqual(said["permissionDecision"], "deny")
                    self.assertIn("Exhibit: only Exhibit writes %s" % name, said["permissionDecisionReason"])
                    self.assertIn("/exhibit:accept", said["permissionDecisionReason"])

    def test_a_custom_evidence_folder_is_guarded_too(self):
        write(self.root / "exhibit.yml", "evidence_dir: proof\n")
        self.assertIn("deny", self.before("proof/.ledger/s1.jsonl"))
        self.assertEqual(self.before(".evidence/.ledger/s1.jsonl", content="x").count("only Exhibit writes"), 0)

    def test_text_that_names_the_records_is_noted_not_refused(self):
        write(self.root / ".evidence" / "t" / "CRITERIA.md", "x")
        said = self.before("tools/forge.py", content="from exhibit_core import ledger")
        self.assertNotIn("only Exhibit writes", said)
        self.assertEqual([line.get("file") for line in self.lines() if line.get("event") == "records_touch"], ["tools/forge.py"])
        self.before("b.py", tool="MultiEdit", edits=[{"old_string": "a", "new_string": "open('.evidence/.ledger/x')"}])
        self.assertEqual(sum(line.get("event") == "records_touch" for line in self.lines()), 2)

    def test_other_edits_are_not_touches(self):
        self.before("app.py", content="print(1)")
        self.assertFalse(any(ledger.touches_records(line, self.root) for line in self.lines()))
        for command, touches in (("cat .evidence/.ledger/s1.jsonl", True), ("type docs\\testing\\accepted\\a.json", True),
                                 ("python scripts/exhibit.py verify", False), ("git status", False)):
            self.assertEqual(ledger.touches_records({"tool": "Bash", "command": command}, self.root), touches, command)


class BeforeEditSpeedTest(unittest.TestCase):
    """It runs before every edit, so when it has nothing to say it must cost next to nothing."""

    def test_silent_calls_are_fast(self):
        root = temp_repo(self)
        ledger.mark(ledger.ledger_path(root, "s1"), "criteria_note", file="app.py")
        for _ in range(200):
            ledger.mark(ledger.ledger_path(root, "s1"), "start")
        event = {"hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": "Edit", "tool_input": {"file_path": "a.py"}}
        took = []
        for _ in range(20):
            began = time.perf_counter()
            ledger.before_edit(event, root)
            took.append(time.perf_counter() - began)
        self.assertLess(sorted(took)[10], 0.020)


if __name__ == "__main__":
    unittest.main()
