"""Break loops, and keep a request within the team's limits.

Only exact facts stop anything: the same command, failing again, with no file changed in between. A tool call limit tells
the agent to stop and report. Tokens are read from Claude Code's transcript, which can lag, so they only warn.
"""
import json
import re
from pathlib import Path

from . import hookio, ledger
from .config import settings
from .fingerprint import fingerprint

WARN_BEFORE = 2  # tell the agent this many failures before stopping it
# Asking again is the point of these: they wait for something outside the project.
WAITS = re.compile(r"\b(sleep|start-sleep|timeout|until|while|watch|ping|curl|wget|invoke-webrequest|invoke-restmethod|"
                   r"test-netconnection|wait-on|pg_isready|nc|kubectl|docker|gh\s+(run|pr|api))\b", re.I)
# These read the task folder, whose files the agent may have just corrected.
OWN = re.compile(r"exhibit\.py[\"']?\s+(?!run\b)", re.I)


def after_failure(event, root, path):
    """Called when a command fails. Stops the turn if it keeps failing the same way."""
    most = settings(root)[0]["limits"]["same_failure"]
    mine = ledger.describe(event, root)
    if not most or not mine or not mine.get("failed") or WAITS.search(mine["command"]) or OWN.search(mine["command"]):
        return
    lines = ledger.read(path)
    count = same_failures(lines, mine)
    if count < 2:
        return
    state = fingerprint(root)
    seen = [line for line in lines if line.get("event") == "failing" and line.get("command") == mine["command"]
            and line.get("prompt") == mine.get("prompt")]
    if seen and seen[-1].get("fingerprint") != state:
        ledger.mark(path, "failing", command=mine["command"], prompt=mine.get("prompt"), fingerprint=state, since=count)
        return  # something else changed a file, so this isn't the same attempt
    if not seen:
        ledger.mark(path, "failing", command=mine["command"], prompt=mine.get("prompt"), fingerprint=state, since=1)
    count -= (seen[-1].get("since") or 1) - 1 if seen else 0
    if count >= most:
        hookio.emit_stop("Exhibit stopped the agent: this command failed %d times in a row and no file changed in between: %s. "
                         "Tell it what to try, or type continue. The limit is limits: same_failure in exhibit.yml."
                         % (count, mine["command"][:200]))
    elif count == max(2, most - WARN_BEFORE):
        hookio.emit_note_to_agent(event.get("hook_event_name") or "PostToolUseFailure",
                                  "Exhibit: this command has failed %d times and no file changed in between. Running it again "
                                  "won't help: read the error, change something, or report BLOCKED with a Needs: line."
                                  % count)


def same_failures(lines, mine):
    """How many times in a row this command has failed, in this request, by this agent, with nothing edited in between."""
    count = 0
    for line in reversed(lines):
        if "tool" not in line:
            continue
        if line.get("agent") != mine.get("agent"):
            if line.get("file_path"):
                break  # another agent changed something
            continue
        if line.get("prompt") != mine.get("prompt") or line.get("file_path"):
            break
        if line.get("command") == mine["command"]:
            if not line.get("failed"):
                break
            count += 1
        elif line.get("changes_files"):
            break
    return count


def after_call(event, root, path):
    """Called in the background after a command or an edit. Says so once when a limit is passed."""
    limits = settings(root)[0]["limits"]
    prompt = event.get("prompt_id")
    if not prompt or not (limits["tool_calls"] or limits["tokens"]):
        return
    name = event.get("hook_event_name") or "PostToolUse"
    lines = ledger.read(path)
    if limits["tool_calls"]:
        calls = calls_in(lines, prompt)
        if calls >= limits["tool_calls"] and not _told(lines, "tool_calls", prompt):
            ledger.mark(path, "limit", limit="tool_calls", prompt=prompt)
            hookio.emit_context(name, "Exhibit: this request has used %d commands and edits, which is the team's limit. Stop now: "
                                "start nothing new, and report what's done, what isn't and what you'd do next." % calls,
                                "Exhibit: the agent reached the limit of %d commands and edits for one request, and was told "
                                "to stop and report." % limits["tool_calls"])
            return
    if limits["tokens"] and not _told(lines, "tokens", prompt):
        used = tokens_used(event.get("transcript_path"), path.with_suffix(".tokens.json"), prompt)
        if used >= limits["tokens"]:
            ledger.mark(path, "limit", limit="tokens", prompt=prompt)
            hookio.emit_context(name, "Exhibit: this request has used about %s new tokens, over the team's budget of %s. Finish "
                                "in as few steps as you can." % (_thousands(used), _thousands(limits["tokens"])),
                                "Exhibit: this request has used about %s new tokens; the budget is %s. Nothing was stopped."
                                % (_thousands(used), _thousands(limits["tokens"])))


def calls_in(lines, prompt):
    return sum(1 for line in lines if "tool" in line and line.get("prompt") == prompt and not line.get("evidence"))


def is_over(lines, prompt):
    """Return True if the agent was told to stop in this request, so the stop gate mustn't send it back."""
    return bool(prompt) and _told(lines, "tool_calls", prompt)


def _told(lines, limit, prompt):
    return any(line.get("event") == "limit" and line.get("limit") == limit and line.get("prompt") == prompt for line in lines)


def tokens_used(transcript, memory, prompt):
    """New tokens in this request: input, cache writes and output. Cache reads cost little, so they aren't counted."""
    try:
        size = Path(transcript).stat().st_size
    except (OSError, TypeError):
        return 0
    try:
        state = json.loads(memory.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    if not isinstance(state, dict) or state.get("prompt") != prompt or state.get("offset", 0) > size:
        state = {"prompt": prompt, "offset": size, "messages": {}}
    with open(str(transcript), "rb") as file:
        file.seek(state["offset"])
        data = file.read()
    end = data.rfind(b"\n") + 1  # leave a half-written line for next time
    for raw in data[:end].split(b"\n"):
        try:
            message = json.loads(raw.decode("utf-8")).get("message")
            usage = message["usage"]
            # A message is written once for each part of it, with the same usage each time.
            state["messages"][str(message.get("id"))] = sum(int(usage.get(k) or 0) for k in (
                "input_tokens", "cache_creation_input_tokens", "output_tokens"))
        except (ValueError, AttributeError, KeyError, TypeError):
            continue
    state["offset"] += end
    memory.write_text(json.dumps(state), encoding="utf-8")
    return sum(state["messages"].values())


def _thousands(number):
    return "{:,}".format(number)
