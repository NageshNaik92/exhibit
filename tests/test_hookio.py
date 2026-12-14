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
