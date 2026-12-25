"""Break loops, and keep a request within the team's limits.

Only exact facts stop anything: the same command, failing again, with no file changed in between. A tool call limit tells
the agent to stop and report. Tokens are read from Claude Code's transcript, which can lag, so they only warn. A file
changed back to an earlier version twice in one request only warns too: going back can be the right thing to do.
Each of these is written to the log, so /exhibit:report and the pull request text can say it happened.
"""
import datetime
import json
import re
from pathlib import Path

from . import hookio, ledger
from .config import settings
from .fingerprint import fingerprint

WARN_BEFORE = 2  # tell the agent this many failures before stopping it
# Asking again is the point of these: they wait for something outside the project.
WAIT_WORDS = ("sleep, start-sleep, timeout, until, while, watch, ping, curl, wget, invoke-webrequest, invoke-restmethod, "
              "test-netconnection, wait-on, pg_isready, nc, kubectl, docker")
WAITS = re.compile(r"\b(" + "|".join(WAIT_WORDS.split(", ")) + r"|gh\s+(run|pr|api))\b", re.I)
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
        ledger.mark(path, "limit", limit="same_failure", prompt=mine.get("prompt"), command=mine["command"], count=count)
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
    circles = limits["same_failure"] and event.get("tool_name") in ledger.FILE_TOOLS
    if not prompt or not (limits["tool_calls"] or limits["tokens"] or circles):
        return
    name = event.get("hook_event_name") or "PostToolUse"
    # Only an edit needs the whole ledger. The counts kept beside it answer the rest.
    if circles and _back_and_forth(ledger.read(path), prompt, event.get("agent_id"), path, name):
        return
    if limits["tool_calls"]:
        counts = ledger.read_counts(path).get(prompt) or {}
        calls = counts.get("calls", 0)
        if calls >= limits["tool_calls"] and "tool_calls" not in counts.get("told", []) \
                and ledger.claim(path, prompt, "tool_calls")[1]:
            ledger.mark(path, "limit", limit="tool_calls", prompt=prompt, calls=calls)
            hookio.emit_context(name, "Exhibit: this request has used %d commands and edits, which is the team's limit. Stop now: "
                                "start nothing new, and report what's done, what isn't and what you'd do next." % calls,
                                "Exhibit: the agent reached the limit of %d commands and edits for one request, and was told "
                                "to stop and report." % limits["tool_calls"])
            return
    if limits["tokens"] and "tokens" not in (ledger.read_counts(path).get(prompt) or {}).get("told", []):
        used = tokens_used(event.get("transcript_path"), path.with_suffix(".tokens.json"), prompt)
        if used >= limits["tokens"] and ledger.claim(path, prompt, "tokens")[1]:
            ledger.mark(path, "limit", limit="tokens", prompt=prompt, used=used, budget=limits["tokens"])
            hookio.emit_context(name, "Exhibit: this request has used about %s new tokens, over the team's budget of %s. Finish "
                                "in as few steps as you can." % (_thousands(used), _thousands(limits["tokens"])),
                                "Exhibit: this request has used about %s new tokens; the budget is %s. Nothing was stopped."
                                % (_thousands(used), _thousands(limits["tokens"])))


def _back_and_forth(lines, prompt, agent, path, name):
    """Warn once if the file just edited went back to an earlier version for the second time in this request.

    Exact facts only: the content hashes the ledger already keeps. Writing the same content twice in a row isn't going back.
    """
    edits = [line for line in lines if line.get("prompt") == prompt and line.get("agent") == agent
             and line.get("post_sha256") and line.get("changes_files") and line.get("tool") in ledger.FILE_TOOLS]
    if not edits:
        return False
    changed = edits[-1]["file_path"]
    versions = []
    for line in edits:
        if line["file_path"] == changed and (not versions or versions[-1] != line["post_sha256"]):
            versions.append(line["post_sha256"])
    back = sum(1 for i, version in enumerate(versions) if version in versions[:i])
    if back < 2 or any(line.get("event") == "circle" and line.get("prompt") == prompt and line.get("file") == changed
                       for line in lines):
        return False
    ledger.mark(path, "circle", prompt=prompt, file=changed, times=back)
    hookio.emit_context(name, "Exhibit: %s is back to a version it had earlier in this request, for the second time. You may be "
                              "going in circles: work out why the change keeps being undone before you edit it again, or report "
                              "BLOCKED with a Needs: line." % changed,
                        "Exhibit: the agent changed %s back to an earlier version twice in this request, and was told it may "
                        "be going in circles. Nothing was stopped." % changed)
    return True


def reached(root, since=None):
    """What the limits did, oldest first, as sentences for a person. since is a Unix time: only what happened after it."""
    from .paths import evidence_dir
    found = []
    for path in sorted((evidence_dir(root) / ".ledger").glob("*.jsonl")):
        for line in ledger.read(path):
            if line.get("event") in ("limit", "circle"):
                when = _time(line)
                if since is None or when >= since:
                    found.append((when, _said(line)))
    return [text for _, text in sorted(found, key=lambda item: item[0]) if text]


def _said(line):
    limit = line.get("limit")
    if line.get("event") == "circle":
        return "Warned the agent that %s went back to an earlier version twice in one request" % _code(line.get("file"))
    if limit == "same_failure":
        return "Stopped the agent: %s failed %s times in a row, with no file changed in between" % (
            _code(line.get("command")), line.get("count") or "too many")
    if limit == "tool_calls":
        if line.get("calls"):
            return "Told the agent to stop and report after %s commands and edits in one request" % line["calls"]
        return "Told the agent to stop and report at the team's limit of commands and edits"
    if limit == "tokens":
        if line.get("used") and line.get("budget"):
            return "Warned the agent that one request used about %s new tokens, over the budget of %s" % (
                _thousands(line["used"]), _thousands(line["budget"]))
        return "Warned the agent that one request went over the token budget"
    return None


def _code(text):
    text = " ".join(str(text or "?").replace("`", "'").split())
    return "`%s`" % (text[:120] + "..." if len(text) > 120 else text)


def _time(line):
    try:
        return datetime.datetime.fromisoformat(line["ts"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return 0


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
