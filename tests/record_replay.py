"""Turn a recording of a live session into a replay test in tests/fixtures/sessions.

1. Record: set EXHIBIT_RECORD to an empty folder outside the project, start Claude Code with this plugin, and do one task.
   Each hook call adds a line to <folder>/<session>.jsonl.
2. Convert: python tests/record_replay.py <folder>/<session>.jsonl <name> "<what the session shows>"
3. Read tests/fixtures/sessions/<name>.json before you commit it: it holds the project's files and command output.

Project paths become relative, and the session id and transcript path are left out. The newest task folder becomes {task}
and the evidence fingerprint {fingerprint}, so the replay fills in its own. Pauses of 2 seconds or more are kept, at most
2.5 seconds each, because the stop gate compares times. The converter then plays the session and lists any step that
answers differently from the live run: it writes nothing unless every answer is the same.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from tests.helpers import temp_repo  # noqa: E402
from tests.test_replay import SESSIONS, play  # noqa: E402

TASK = re.compile(r"\.evidence/(\d{8}-\d{4}-[a-z0-9-]+)/")
FINGERPRINT = re.compile(r"(Fingerprint:\s*)([0-9a-f]{12,})")
DROP = ("session_id", "transcript_path", "cwd", "permission_mode")
PAUSE, MOST_WAIT = 2, 2.5


def convert(recording, about):
    lines = [json.loads(raw) for raw in Path(recording).read_text(encoding="utf-8").splitlines() if raw.strip()]
    if not lines:
        raise ValueError("%s is empty" % recording)
    tasks = sorted({found for line in lines for path in line.get("write", {}) for found in TASK.findall(path + "/")})
    task = tasks[-1] if tasks else None
    steps, last = [], None
    for line in lines:
        here = _relative(line.get("root") or "")
        step = {}
        if last is not None and line["time"] - last >= PAUSE:
            step["wait"] = min(MOST_WAIT, round(line["time"] - last, 1))
        last = line["time"]
        if line.get("write"):
            step["write"] = {_named(path, task): _named(FINGERPRINT.sub(r"\1{fingerprint}", text), task) if text is not None
                             else None for path, text in line["write"].items()}
        event = {key: value for key, value in line["event"].items() if key not in DROP}
        step["event"] = json.loads(_named(here(json.dumps(event)), task))
        step["answer"] = json.loads(_named(here(json.dumps(line.get("answer") or {})), task))
        steps.append(step)
    return {"about": about, "recorded": "live", "steps": steps}


def _named(text, task):
    return text.replace(task, "{task}") if task else text


def _relative(root):
    """Return a function that takes the project's own path out of JSON text, written either way."""
    forms = {root, root.replace("\\", "/")} - {""}
    forms |= {json.dumps(form)[1:-1] for form in forms}

    def remove(text):
        for form in sorted(forms, key=len, reverse=True):
            text = text.replace(form + "\\\\", "").replace(form + "/", "").replace(form, ".")
        return text
    return remove


class _Folder(unittest.TestCase):
    def runTest(self):
        pass


def differences(session):
    """Play the session in a new repo. Returns the steps whose answer isn't what the live run answered."""
    holder = _Folder()
    try:
        return play(json.loads(json.dumps(session)), temp_repo(holder))
    finally:
        holder.doCleanups()


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    recording, name, about = argv
    session = convert(recording, about)
    differ = differences(session)
    for number, live, now in differ:
        print("step %d answered differently:\n  live:   %s\n  replay: %s" % (number, json.dumps(live), json.dumps(now)))
    if differ:
        print("Nothing written. Cut the steps above, or record again.")
        return 1
    target = SESSIONS / (name + ".json")
    target.write_text(json.dumps(session, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote %s with %d steps. Read it before you commit it." % (target.relative_to(ROOT).as_posix(), len(session["steps"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
