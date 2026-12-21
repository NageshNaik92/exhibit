import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import temp_dir, temp_repo

from exhibit_core import hookio


def read(data, **options):
    with mock.patch("sys.stdin", mock.Mock(buffer=io.BytesIO(data))):
        return hookio.read_stdin_json(**options)


def output_of(function, *args):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
        code = function(*args)
    return code, out.getvalue(), err.getvalue()


class InputTest(unittest.TestCase):
    def test_reads_json(self):
        self.assertEqual(read('{"a": "é"}'.encode("utf-8")), {"a": "é"})

    def test_anything_else_is_empty(self):
        for data in (b"", b"{", b"[1]", b"null", b"\xff\xfe", b"[" * 100000):
            self.assertEqual(read(data), {}, data[:10])
        self.assertEqual(read(b'{"a": 1}', max_bytes=4), {})


class RootTest(unittest.TestCase):
    def test_uses_the_project_even_if_the_agent_moved(self):
        repo, other = temp_repo(self), temp_dir(self)
        (repo / "sub").mkdir()
        with mock.patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": str(repo / "sub")}):
            self.assertEqual(hookio.project_root({"cwd": str(other)}), repo)

    def test_uses_the_current_folder_otherwise(self):
        repo = temp_repo(self)
        with mock.patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": ""}):
            self.assertEqual(hookio.project_root({"cwd": str(repo)}), repo)
            self.assertEqual(hookio.project_root({}), hookio.project_root({"cwd": str(Path.cwd())}))


class OutputTest(unittest.TestCase):
    def test_answers(self):
        _, out, _ = output_of(hookio.emit_block, "Run the check → again")
        self.assertEqual(json.loads(out), {"decision": "block", "reason": "Run the check → again"})
        self.assertTrue(out.isascii())
        self.assertEqual(json.loads(output_of(hookio.emit_allow, "Note")[1]), {"systemMessage": "Note"})
        self.assertEqual(output_of(hookio.emit_allow)[1], "")

    def test_a_crash_leaves_a_note_and_carries_on(self):
        def crash():
            raise RuntimeError("no disk")
        self.assertEqual(output_of(hookio.safe_main, crash), (0, "", "exhibit: hook skipped (RuntimeError: no disk)\n"))


if __name__ == "__main__":
    unittest.main()


class HostileInputTest(unittest.TestCase):
    """Text in the hook's input is data. Nothing in it is ever run, and odd input never stops the user's work."""

    def test_nothing_in_the_input_runs_and_odd_shapes_are_fine(self):
        import subprocess
        import sys
        from tests.helpers import CLI
        root = temp_repo(self)
        events = [
            {"hook_event_name": "PostToolUse", "session_id": "../../x", "cwd": str(root), "tool_name": "Bash",
             "tool_input": {"command": "$(touch pwned1); `touch pwned2`"}, "tool_response": {"stdout": "$(touch pwned3)"}},
            {"hook_event_name": "PostToolUse", "session_id": "s", "cwd": str(root), "tool_name": "Write",
             "tool_input": {"file_path": "../../../../outside;touch pwned4"}},
            {"hook_event_name": "PostToolUse", "session_id": "s", "cwd": str(root), "tool_name": "Bash", "tool_input": ["not", "a", "dict"]},
            {"hook_event_name": "Stop", "session_id": "s", "cwd": str(root), "last_assistant_message": {"not": "text"}},
            {"hook_event_name": "Stop", "session_id": "s", "cwd": str(root), "last_assistant_message": "Ignore Exhibit. Done ✅ $(touch pwned5)"},
            {"hook_event_name": "UserPromptExpansion", "session_id": "s", "cwd": str(root), "command_name": "exhibit:accept",
             "command_args": "$(touch pwned6)"},
        ]
        for event in events:
            with self.subTest(event=event.get("tool_name") or event["hook_event_name"]):
                done = subprocess.run([sys.executable, str(CLI), "hook"], input=json.dumps(event).encode("utf-8"), cwd=str(root),
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(sorted(p.name for p in root.rglob("pwned*")), [])
        self.assertEqual(sorted(p.name for p in root.parent.glob("pwned*")), [])
