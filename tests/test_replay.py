"""Play recorded sessions through the real hook command, and check that Exhibit answers as it did when they were recorded.

Each file in tests/fixtures/sessions holds the steps of one session: files the agent wrote, and the hook events Claude Code
sent, each with the answer Exhibit gave. A change that alters any answer fails here, at no cost: no model is called.

To record the answers again after a deliberate change: EXHIBIT_UPDATE_REPLAYS=1, run this file, and read the diff.
To add a session captured from a live run, see tests/record_replay.py.
"""
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.helpers import CLI, ROOT, temp_dir, temp_repo, write

from exhibit_core.fingerprint import fingerprint

SESSIONS = ROOT / "tests" / "fixtures" / "sessions"
UPDATE = os.environ.get("EXHIBIT_UPDATE_REPLAYS") == "1"


class ReplayTest(unittest.TestCase):
    def test_there_are_sessions_for_each_kind_of_answer(self):
        names = {path.stem for path in SESSIONS.glob("*.json")}
        self.assertTrue({"send-back-then-pass", "loop-stop", "back-and-forth", "clean-run"} <= names, names)

    def test_every_session_gets_the_recorded_answers(self):
        for path in sorted(SESSIONS.glob("*.json")):
            with self.subTest(session=path.stem):
                self.replay(path)

    def replay(self, path):
        session = json.loads(path.read_text(encoding="utf-8"))
        for number, expected, answer in play(session, temp_repo(self), UPDATE):
            self.assertEqual(answer, expected, "%s, step %d: %s" % (path.name, number, session["steps"][number - 1].get("about", "")))
        if UPDATE:
            path.write_text(json.dumps(session, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class RecordTest(unittest.TestCase):
    """A session recorded through the real hook command becomes a replay test with the same answers."""

    def test_a_recorded_session_replays_with_the_same_answers(self):
        from tests import record_replay
        root, out = temp_repo(self), temp_dir(self)
        session = json.loads((SESSIONS / "send-back-then-pass.json").read_text(encoding="utf-8"))
        task = time.strftime("%Y%m%d-%H%M-cart-total")
        live = []
        for step in session["steps"]:  # sent as Claude Code sends them: real paths, a session id, a transcript
            for name, text in step.get("write", {}).items():
                write(root / name.replace("{task}", task), text.replace("{fingerprint}", fingerprint(root)).replace("{task}", task))
            if "event" not in step:
                continue
            event = json.loads(json.dumps(step["event"]).replace("{task}", task))
            if "file_path" in event.get("tool_input", {}):
                event["tool_input"]["file_path"] = str(root / event["tool_input"]["file_path"])
            event.update(session_id="live-1", transcript_path=str(out / "t.jsonl"), cwd=str(root))
            done = subprocess.run([sys.executable, str(CLI), "hook"], cwd=str(root), input=json.dumps(event).encode("utf-8"),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                                  env=dict(os.environ, CLAUDE_PROJECT_DIR=str(root), EXHIBIT_RECORD=str(out / "rec")))
            self.assertEqual(done.stderr, b"")
            live.append(json.loads(done.stdout) if done.stdout.strip() else {})
        recorded = [step["answer"] for step in session["steps"] if "event" in step]
        self.assertEqual(live, [fill(answer, task) for answer in recorded], "recording changes no answer")
        self.assertTrue(any(answer.get("decision") == "block" for answer in live), "a send-back is in it")

        converted = record_replay.convert(out / "rec" / "live-1.jsonl", "recorded")
        self.assertEqual(record_replay.differences(converted), [])
        text = json.dumps(converted)
        for private in (str(root), root.as_posix(), json.dumps(str(root))[1:-1], "live-1", "t.jsonl", task):
            self.assertNotIn(private, text)
        self.assertIn(".evidence/{task}/EVIDENCE.md", text)
        self.assertIn("Fingerprint: {fingerprint}", text)
        self.assertIn('"file_path": "app.py"', text)

    def test_files_that_hold_secrets_whole_are_never_copied(self):
        from exhibit_core import recorder
        root = temp_repo(self)
        for name in (".env", ".env.local", "deploy.pem", "id_ed25519", "credentials.json", "server.key", "app.py"):
            write(root / name, "x\n")
        _, texts = recorder._files(root)
        self.assertIn("app.py", texts)
        self.assertEqual(sorted(set(texts) & {".env", ".env.local", "deploy.pem", "id_ed25519", "credentials.json", "server.key"}), [])

    def test_a_replay_is_never_recorded(self):
        root, out = temp_repo(self), temp_dir(self)
        event = {"hook_event_name": "PostToolUse", "session_id": "s", "tool_name": "Bash", "tool_input": {"command": "ls"}}
        with mock.patch.dict(os.environ, {"EXHIBIT_RECORD": str(out)}):
            hook(root, event, "x")
        self.assertEqual(list(out.iterdir()), [])

    def test_secrets_are_masked_and_only_changes_are_kept(self):
        from exhibit_core import recorder
        root, out = temp_repo(self), temp_dir(self)
        key = "sk-ant-" + "a1" * 20
        write(root / "settings.env", "KEY=%s\nPGPASSWORD=\"hunter2\"\n" % key)
        recorder.save(out, {"session_id": "s", "tool_input": {"command": "echo " + key}}, {}, root)
        write(root / "app.py", "print(2)\n")
        (root / "settings.env").unlink()
        recorder.save(out, {"session_id": "s"}, {}, root)
        first, second = [json.loads(line) for line in (out / "s.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn(key, json.dumps(first))
        self.assertNotIn("hunter2", json.dumps(first))
        self.assertIn("[masked]", first["write"]["settings.env"])
        self.assertIn("app.py", first["write"], "the first call keeps every text file")
        self.assertNotIn(".git/HEAD", first["write"])
        self.assertEqual(second["write"], {"app.py": "print(2)\n", "settings.env": None}, "then only what changed")


def play(session, root, update=False):
    """Play a session in the repo at root. Returns (step number, recorded answer, answer now) where they differ.

    With update, the session's answers are replaced by what Exhibit answers now."""
    task = time.strftime("%Y%m%d-%H%M-replay")
    differ = []
    for number, step in enumerate(session["steps"], 1):
        time.sleep(step.get("wait") or 0)  # the stop gate compares times, so a recorded pause is kept
        for name, text in step.get("write", {}).items():
            path = root / name.replace("{task}", task)
            if text is None:
                if path.exists():
                    path.unlink()
                continue
            text = text.replace("{fingerprint}", fingerprint(root)) if "{fingerprint}" in text else text
            write(path, text.replace("{task}", task))
        if "event" not in step:
            continue
        answer = hook(root, step["event"], task)
        if update:
            step["answer"] = json.loads(json.dumps(answer).replace(task, "{task}"))
            continue
        expected = fill(step.get("answer", {}), task)
        if answer != expected:
            differ.append((number, expected, answer))
    return differ


def hook(root, event, task):
    event = dict({"session_id": "replay", "transcript_path": str(root / "transcript.jsonl"), "cwd": str(root),
                  "permission_mode": "default"}, **json.loads(json.dumps(event).replace("{task}", task)))
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root))
    env.pop("EXHIBIT_RECORD", None)  # a replay is never recorded
    done = subprocess.run([sys.executable, str(CLI), "hook"], cwd=str(root), input=json.dumps(event).encode("utf-8"),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, env=env)
    out = done.stdout.decode("utf-8").strip()
    if done.stderr.strip() or len(out.splitlines()) > 1:
        raise AssertionError("a hook must answer once and quietly: %r %r" % (out, done.stderr))
    return json.loads(out) if out else {}


def fill(answer, task):
    return json.loads(json.dumps(answer).replace("{task}", task))


if __name__ == "__main__":
    unittest.main()
