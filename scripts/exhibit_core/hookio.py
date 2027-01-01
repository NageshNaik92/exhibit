"""Read what Claude Code sends to a hook, and answer it.

A hook must never get in the way of the user's work, so every error ends in
exit code 0.
"""
import json
import os
import sys
from pathlib import Path


_HEARD = {}  # what this call was sent, and what it answered, for the recorder
_SAID = []


def main():
    """Every hook starts here. Claude Code says which one it is."""
    safe_main(_run)
    if os.environ.get("EXHIBIT_RECORD"):
        safe_main(_record)
    return 0


def _record():
    from . import recorder
    event = _HEARD.get("event") or {}
    recorder.save(os.environ["EXHIBIT_RECORD"], event, _SAID[-1] if _SAID else {}, project_root(event))


def _run():
    event = read_stdin_json()
    _HEARD["event"] = event
    name = event.get("hook_event_name")
    # Each one loads only what it needs, because the ledger runs after every tool call.
    if name in ("PostToolUse", "PostToolUseFailure"):
        from . import ledger
        root = project_root(event)
        said = ledger.record(event, root)
        from . import limits
        path = ledger.ledger_path(root, event.get("session_id"))
        if name == "PostToolUseFailure":
            limits.after_failure(event, root, path)
        elif not said:  # one answer at most
            limits.after_call(event, root, path)
    elif name == "PreToolUse":
        from . import ledger
        ledger.before_edit(event, project_root(event))
    elif name == "Stop":
        from . import gate
        gate.stop(event, project_root(event))
    elif name == "UserPromptExpansion":
        from . import accepted
        accepted.accept(event, project_root(event))


def read_stdin_json(max_bytes=50_000_000):
    """Return the hook's input, or {} if it can't be read."""
    try:
        data = sys.stdin.buffer.read(max_bytes + 1)
        value = json.loads(data.decode("utf-8")) if len(data) <= max_bytes else {}
    except (OSError, ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def project_root(event):
    """Return the top folder of the project that the session was started in.

    The agent's current folder can change, so it's only used if there's nothing better.
    """
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd())
    # Looking for .git is much faster than starting Git, and this runs after every tool call.
    for folder in [start] + list(start.parents):
        if (folder / ".git").exists():
            return folder
    return start


def emit_block(reason, note=None):
    """Stop what was about to happen, and say why. The note is shown to the user."""
    answer = {"decision": "block", "reason": reason}
    if note:
        answer["systemMessage"] = note
    _emit(answer)


def emit_stop(reason):
    """End the agent's turn, and tell the user why. Only works from a hook that the agent waits for."""
    _emit({"continue": False, "stopReason": reason})


def emit_allow(note=None):
    """Carry on. The note is shown to the user."""
    if note:
        _emit({"systemMessage": note})


def emit_pre_deny(reason):
    """Before a tool runs: don't run it, and tell the agent why. It can try again."""
    _emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                  "permissionDecisionReason": reason}})


def emit_note_to_agent(event_name, context):
    """Tell only the agent something, without stopping it. From a background hook it arrives on the next turn."""
    _emit({"hookSpecificOutput": {"hookEventName": event_name, "additionalContext": context}})


def emit_context(event_name, context, note):
    """Carry on, and tell both the agent and the user something."""
    _emit({"systemMessage": note, "hookSpecificOutput": {"hookEventName": event_name, "additionalContext": context}})


def safe_main(function):
    """Run a hook. If it fails, leave a short note and carry on."""
    try:
        function()
    except Exception as error:  # whatever goes wrong here, the user's work comes first
        try:
            print("exhibit: hook skipped (%s: %s)" % (type(error).__name__, str(error)[:200]), file=sys.stderr)
        except (OSError, ValueError):
            pass
    return 0


def _emit(answer):
    _SAID.append(answer)
    sys.stdout.write(json.dumps(answer) + "\n")  # ASCII only, so the console's encoding doesn't matter
    sys.stdout.flush()
