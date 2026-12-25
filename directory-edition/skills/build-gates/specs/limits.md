# Limits: break loops, and keep a request within the team's limits

**Runs** inside the [ledger](ledger.md)'s hook, after the line is written. Only exact facts stop anything: the same command failing again, with no file changed in between. The tool call limit tells the agent to stop and report. Tokens are read from Claude Code's transcript, which can lag, so they only warn. A file going back to an earlier version twice in one request only warns too: going back can be right. Each of these is written to the ledger, so a report can say it happened.

Settings: `limits.same_failure` (default 5), `limits.tool_calls` (default 400), `limits.tokens` (default 0). 0 turns each off.

## The same failure

On `PostToolUseFailure`. Skip it if `same_failure` is 0, the line isn't `failed`, or the command matches `WAITS` (it waits for something outside the project, so asking again is the point) or `OWN` (it reads the task folder, which the agent may have just corrected). In `WAITS`, `WORDS` is the comma-separated words on its line, joined with `|` into one alternation.

1. **Count** the failures in a row: go back through the ledger's tool lines, newest first. Skip a line from another agent (`agent` differs), unless it has `file_path`: then stop. Stop at a line from another request or with `file_path`. If it's the same command: stop if it didn't fail, else count one. Stop at any other command with `changes_files`.
2. If the count is under 2, stop.
3. Take the current fingerprint. Find the `failing` lines for this command and request. If there are some and the last one's fingerprint differs, something else changed a file: add `failing` with `command`, `prompt`, `fingerprint`, `since: <count>` and stop. If there are none, add one with `since: 1`.
4. Take away (the last `failing` line's `since`, or 1) minus 1 from the count.
5. If the count reaches the limit: add `limit` with `limit: same_failure`, `prompt`, `command`, `count`, and **end the turn**: `Exhibit stopped the agent: this command failed <count> times in a row and no file changed in between: <first 200 characters of the command>. Tell it what to try, or type continue. The limit is limits: same_failure in exhibit.yml.`
6. If the count equals the larger of 2 and (the limit minus 2), send the agent: `Exhibit: this command has failed <count> times and no file changed in between. Running it again won't help: read the error, change something, or report BLOCKED with a Needs: line.`

```text
WORDS:               sleep, start-sleep, timeout, until, while, watch, ping, curl, wget, invoke-webrequest, invoke-restmethod, test-netconnection, wait-on, pg_isready, nc, kubectl, docker
WAITS (IGNORECASE):  \b(WORDS|gh\s+(run|pr|api))\b
OWN (IGNORECASE):    <the gate program's file name, as a regular expression>["']?\s+(?!run\b)
```

## After a call

On `PostToolUse`, if the ledger said nothing. Skip it if there's no `prompt_id`, or every limit is off. In this order, stopping at the first that answers:

1. **Going in circles** (only for an edit, and only if `same_failure` isn't 0). Take this request's edit lines by this agent with `post_sha256` and `changes_files`. For the file just edited, list its versions in order, dropping a version equal to the one before it. Count the versions that appeared earlier in the list. If that's 2 or more and no `circle` line has this request and file, add `circle` with `prompt`, `file`, `times`, and send both:
   - agent: `Exhibit: <file> is back to a version it had earlier in this request, for the second time. You may be going in circles: work out why the change keeps being undone before you edit it again, or report BLOCKED with a Needs: line.`
   - user: `Exhibit: the agent changed <file> back to an earlier version twice in this request, and was told it may be going in circles. Nothing was stopped.`
2. **Tool calls.** If this request's count reached `tool_calls`, `tool_calls` isn't in its `told` list, and claiming it succeeds (below), add `limit` with `limit: tool_calls`, `prompt`, `calls`, and send both:
   - agent: `Exhibit: this request has used <calls> commands and edits, which is the team's limit. Stop now: start nothing new, and report what's done, what isn't and what you'd do next.`
   - user: `Exhibit: the agent reached the limit of <limit> commands and edits for one request, and was told to stop and report.`
3. **Tokens.** If `tokens` isn't 0 and isn't in `told`: count this request's new tokens (below). If they reach the budget and claiming succeeds, add `limit` with `limit: tokens`, `prompt`, `used`, `budget`, and send both:
   - agent: `Exhibit: this request has used about <used> new tokens, over the team's budget of <budget>. Finish in as few steps as you can.`
   - user: `Exhibit: this request has used about <used> new tokens; the budget is <budget>. Nothing was stopped.`

Numbers are written with thousands separators, such as `150,000`.

## The counts file

`<session>.calls.json` beside the ledger: `{"order": [prompt ids], "prompts": {prompt: {"calls": n, "told": [limits]}}}`. It keeps only the 3 newest requests, because a late hook from the request before still counts there. So nothing has to read the whole ledger after every call.

- **Every change** holds an exclusive lock on the file while it reads, changes and rewrites it (on Windows, lock byte 2^30; elsewhere, an exclusive file lock).
- **Counting a call:** add 1 to the request's `calls`. For a request not in the file yet, count its tool lines in the ledger that aren't `evidence`, at least 1 (this call is one of them), and take `told` from its `limit` lines.
- **Claiming** a limit: add it to `told` and succeed only if it wasn't there. So two hooks at once tell the agent once.

## Tokens

New tokens are input, cache writes and output; cache reads cost little, so they aren't counted. Read the transcript from where the last read stopped, kept in `<session>.tokens.json` as `{"prompt", "offset", "messages"}`. Start again from the transcript's current end if the request changed or the file got shorter. Read whole lines only. For each line whose `message` has `usage`, set `messages[message.id]` to `input_tokens + cache_creation_input_tokens + output_tokens`: a message is written once for each part, with the same usage each time. The total is the sum.

## Conformance

### Behaviour cases

| Given | Then |
|---|---|
| The same command fails twice, `same_failure: 5` | No answer |
| It fails a 3rd time (5 minus 2) | The note to the agent |
| It fails a 5th time, with nothing edited in between | `limit` line; the turn ends |
| A file is edited between failures | The count starts again |
| `sleep 5 && pg_isready` fails 6 times | No answer: it waits for something outside |
| The 400th command or edit in one request | Told to stop and report, once |
| Two hooks reach the limit at the same moment | Told once |
| The stop gate, after the agent was told to stop | Never blocks; says the work isn't proved |
| A file is edited to versions A, B, A, B in one request | The circles warning at the 4th edit, and not again for that file |
| A file is written with the same content twice in a row | Not going back |
| `limits.tokens: 150000`, the request used 160,000 new tokens | Both told, once; nothing stops |
| Every limit set to 0 | Nothing is checked |
