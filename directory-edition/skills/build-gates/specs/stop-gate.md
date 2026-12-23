# The stop gate: no "done" that isn't proved

**Runs on** `Stop`, which Claude Code sends when the agent is about to finish its turn. It only acts when the agent changed project files in this session **and** its last message claims that the work is finished. Then the first problem it finds goes back to the agent. **If anything goes wrong in here, the agent is let go** with the note `Exhibit couldn't check this answer, so it let it through (<error type>: <first 200 characters of the error>).`, unless an answer was already sent.

`ACCEPT` below means: `To accept the work as it is, type /exhibit:accept and why.`

## 1. Settings

Read `gate.mode` and `gate.max_blocks_per_request` ([overview](overview.md#the-settings-it-reads)).
- If `exhibit.yml` has a problem, use the defaults and add the note `Exhibit couldn't use <the problem>, so it used its default settings.`
- Otherwise, if the settings are looser than the defaults (`warn`, or more than 3 blocks) **and the agent changed the settings in this session**, use `block` and the smaller of the two block counts, and add the note `The agent changed Exhibit's settings in this session, so the stop gate kept its default rules. They apply again in a new session.` The agent changed them if a ledger line has a `file_path` whose file name is `exhibit.yml`, `exhibit.yaml`, `exhibit.json` or `exhibit.local.yml`, or a command line with `changes_files` whose command contains one of those names.

**A note is said once per session.** Keep its text in `<session>.config-note` beside the ledger; if the file already holds the same text, don't add it. A note goes in front of whatever answer the gate sends. If the gate sends nothing else, send the note on its own.

## 2. Should it act?

Carry on (no answer) unless all of these hold:
1. The last message is a **claim** (below).
2. The session has **work**: at least one ledger line that is an edit (has `file_path`, `changes_files` true, path not [ignored](fingerprint.md#what-doesnt-count)), or a command whose `changes_files` is true and which still [changes files](ledger.md#does-a-command-change-files) once routine commands are taken out. Routine means saving work and installing packages: remove every match of `ROUTINE` from the command, after removing its quoted text, before deciding.
3. **Not unchanged**: there's an edit line, or the current fingerprint is `UNAVAILABLE`, or no `start` line has a fingerprint equal to the current one.
4. **Not accepted**: no `accepted` line has a fingerprint equal to the current one. When the fingerprint is `UNAVAILABLE`, accepted means there's an `accepted` line and no work after the last one.

```text
ROUTINE:  \b(?:git\s|(?:npm|pnpm|yarn|bun)\s+(?:install|ci)\b|pip3?\s+(?:un)?install\b)[^;&|\n]*
```

## 3. What isn't proved

The gate's memory for the session is `<session>.gate.json` beside the ledger: a JSON object (anything else counts as `{}`).

Find the problems (section 5). Then, in order:
1. **None:** if any row is `UNVERIFIED` and the memory's `noted` isn't the current fingerprint, send the note `Exhibit: need to check separately: #3 <criterion>; #5 <criterion>.` Write `{"noted": <fingerprint>}`. Stop.
2. If the fingerprint isn't `UNAVAILABLE` and the memory's `released` equals it, carry on: the user already knows.
3. If the agent was told to stop at the [tool call limit](limits.md#after-a-call) in this request (a `limit` line with `limit: tool_calls` and this `prompt`), write `{"released": <fingerprint>}` and send the note `Exhibit: the agent reached the team's limit, and this isn't proved. <summary>. ACCEPT`
4. `blocks` is the memory's `blocks` if its `request` is this `prompt_id`, else 0. If the mode is `warn`, or `blocks` has reached the most allowed, write `{"request", "blocks", "reason": <first problem's code>, "released": <fingerprint>}` and send the note `Exhibit: this isn't proved. <summary>. ACCEPT` (warn) or `Exhibit stopped blocking after <blocks> attempts. <summary>. ACCEPT`.
5. Otherwise write the memory with `blocks + 1` and **block** with the reason `Exhibit: <first problem's message>`. Only when `blocks` was 0, add the note for the user: `Exhibit asked the agent to prove its work. <summary>. ACCEPT`

A problem's **summary** is its message's first sentence, with a capital first letter and a full stop.

## 4. Which evidence

Take the task folders. `start` is the time of the session's first work line. **Recent** folders are those whose `EVIDENCE.md` was modified no more than 2 seconds before `start`, or after it. Check the first 5 recent folders: the first with no problems means the work is proved. If there's no recent folder, or the first with problems isn't the newest task folder, the only problem is `NO_EVIDENCE`: `no evidence for this task. Follow the exhibit skill: write .evidence/<task>/EVIDENCE.md before claiming done.` (summary: `There is no evidence for this task`). Otherwise use that folder's problems.

## 5. A task folder's problems, in order

| Code | When | Message |
|---|---|---|
| (the [evidence check](evidence-check.md)'s codes) | Each problem it finds, in its order | Its message |
| `NO_FINGERPRINT` | The fingerprint is available, and `EVIDENCE.md` has none or `UNAVAILABLE` | `EVIDENCE.md has no fingerprint. Run the gate program's fingerprint command after the last check and write down what it prints.` |
| `STALE_FINGERPRINT` | The fingerprint is available, and the evidence's doesn't [match](fingerprint.md#matching) | `files changed after the evidence was captured. Re-run the checks and update EVIDENCE.md.` |
| `CRITERIA_CHANGED` | Below | criterion #N changed after the work began, with no new Changed: line. Put it back, or add a line `Changed: #N <what changed and why>` to CRITERIA.md. |
| `UNRUN_COMMAND` | Below | `row #N cites "<command>", but no such command ran after the last edit. Run it and record the result.` |
| `NOT_SMALL` | Below | `CRITERIA.md says this is a small change, but <why>. Take out the Size: line, add the criteria and checks that the full method asks for, then verify again.` |
| `OLD_PROOF` | Below | `row #N's proof was saved before the last edit, so it doesn't show the code as it is now. Run the check again and save its output.` |
| `CLAIM_CONTRADICTS_VERDICT` | The verdict is `NOT DONE` or `BLOCKED` | `your message says done, but the verdict is <verdict>. Report the real status.` (summary: `The verdict is <verdict>. Failed: #N <criterion>, ...`) |

**Criteria changed.** Use the first `criteria` line for this folder. If there's none, or `CRITERIA.md` is gone, or it now has more `Changed:` lines than that line recorded, it's fine. Otherwise compare each number's text, with runs of spaces made one, and report the lowest number that differs, was added or was removed.

**Commands not run.** `since` is the last edit's time minus 2 seconds (0 if no edits). `ran` is every ledger command at or after `since`. If any is 2,000 characters or longer, skip this check: the ledger doesn't have the whole command. Commands the gate program's `run` saved since then count as run, with the command from each log's first line. In every command, replace a Python interpreter name with `python` (pattern `PYTHON`). For each row that isn't `UNVERIFIED`, for each `backticked` part of its Check cell: split it at `&&`, `||`, `;`, `|` and new lines; take the first part whose first word, without folders, quotes or `.exe`, `.cmd` or `.bat`, is in `TOOLS`; its words are that tool and the next word. It's run if some command in `ran` contains them in order, with anything but `; & |` or a new line between them, and no letter, digit, `_` or `-` just before or after. Report the first row that isn't run. A cited part with no tool is not a command: skip it.

```text
PYTHON (IGNORECASE):  (?<![\w.-])(?:python[\d.]*|py)(?:\.exe)?["']?(?:\s+-[23][\d.]*)?(?=\s)
TOOLS: bq cargo dbsqlcli dbt dotnet duckdb go gradle make mariadb mvn mysql node npm playwright pnpm psql pytest python snow snowsql sqlcmd sqlite3 sqlplus yarn
```

**Not small.** Only when `CRITERIA.md` has a line starting `Size: small`. Take the edited files, leaving out those under `docs/`. The first that ends in `.sql`, `.ipynb`, `.csv` or `.parquet` (data), `.tsx`, `.jsx`, `.vue`, `.svelte`, `.html`, `.css`, `.scss`, `.sass` or `.less` (UI), or `.yml`/`.yaml` in a dbt project (data) gives `<file> is a <kind> file`. Otherwise, leaving out tests (a `test/`, `tests/`, `__tests__/` or `spec/` folder, a name starting `test_`, or `.test.`/`_test.`/`.spec.`/`_spec.` in the name), more than 3 files gives `it changed <n> files, and small means at most 3`.

**Old proof.** If there are edits, for each row that isn't `UNVERIFIED`: take its proof files that exist in the task folder, leaving out baselines (names starting `00-`). If there are some and every one was modified before the last edit minus 2 seconds, report that row.

## Claims

A missed claim costs little, but a false alarm annoys people, so anything unclear is not a claim. Text that isn't a string is not a claim.

1. If there's a verdict line (`VERDICT`), the **last** one decides. The pattern captures `done`, `not done` or `blocked`, and only `done` is a claim, so `DONE WITH 1 UNVERIFIED` is a claim too.
2. Remove code (`CODE`). If `WAITING` matches, it's not a claim.
3. Split into sentences after `. ! ? :` followed by space, and at new lines. If the last sentence, without trailing `* _` and spaces, ends with `?` and `OFFER` doesn't match it, it's not a claim.
4. It's a claim if any sentence that doesn't end with `?` has a `CLAIM` match with no `DOUBT` match in the 5 words before it, counting only from the last `,` or `;` before the match.

~~~text
VERDICT (IGNORECASE, MULTILINE):  ^[\s>*_-]*verdict\W+(not done|blocked|done)
CODE (DOTALL):  ```.*?(?:```|\Z)|`[^`\n]*`

CLAIM (VERBOSE, IGNORECASE):
  ✅ | 🎉
  | \b(?:done|completed|finished|implemented)\b
  | \b(?:is|are|it's|now|fully|work|task)\s+complete\b | ^\W*complete\b(?=\W*$)
  | \bfixed\b(?![-\s]*(?:width|height|size|length|point|rate|cost|price|set|number|position|value))
  | \btests?\s+(?:(?:now|all|also|still|have|are)\s+){0,2}pass(?:es|ed|ing)?\b
  | \b(?:now|it|everything|all|feature|page|fix)\s+works?\b(?!\s+(?:by|like|with|on|in|as\s+follows))
  | \bwork(?:s|ing)\s+(?:now|again|correctly|properly|fine|as\s+(?:expected|intended)|end[\s-]to[\s-]end)\b
  | \b(?:is|are)\s+(?:now\s+)?working\b(?!\s+on\b)
  | \bready\s+(?:to|for)\s+(?:be\s+)?(?:merged?|review(?:ed)?|ship(?:ped)?|use|commit(?:ted)?|deploy(?:ed)?|go)\b
  | \b(?:i|we)(?:['’]ve|\s+have)?\s+(?:now\s+|just\s+|also\s+)?
    (?:added|updated|created|changed|removed|deleted|renamed|refactored|rewrote|rewritten|replaced|built|moved)\b

DOUBT (VERBOSE, IGNORECASE):
  \b(?:not|never|no|isn['’]t|aren['’]t|wasn['’]t|hasn['’]t|haven['’]t|don['’]t|doesn['’]t|didn['’]t|can['’]?t|cannot
  |couldn['’]t|won['’]t|if|once|when|until|unless|before|after|will|would|should|could|can|may|might|must|to|be|partly|partially
  |almost|nearly|half|what|how|why|whether|get|getting|being|only\s+part)\b

WAITING (VERBOSE, IGNORECASE):
  \bneed\s+(?:your|you\s+to)\b | \b(?:i['’]m|i\s+am|is|are|am)\s+(?:still\s+)?(?:blocked|stuck)\b
  | \b(?:waiting|wait)\s+(?:for|on)\s+(?:your|you)\b
  | \b(?:not|n['’]t)\s+(?:yet\s+)?(?:done|finished|complete|fixed|ready)\b | \bnot\s+yet\b
  | \bstill\s+(?:fail(?:s|ing)?|broken|running)\b | \btests?\s+(?:(?:still|are|is)\s+){0,2}fail(?:s|ed|ing)?\b

OFFER (IGNORECASE):
  \b(?:want\s+me|would\s+you\s+like|do\s+you\s+want|shall\s+i|should\s+i\s+(?:also|commit|push|merge|open|go\s+ahead)|anything\s+else|let\s+me\s+know)\b
~~~

## Conformance

### Claim cases

In these cells, `\n` stands for a new line.

| Message | Claim? |
|---|---|
| Done! | yes |
| done | yes |
| Done ✅ | yes |
| All set 🎉 | yes |
| I fixed the login bug. | yes |
| I've added the export button to the Orders page. | yes |
| The fix is complete. | yes |
| Implemented the parser and its tests. | yes |
| All tests pass. | yes |
| All 41 tests passed. | yes |
| It works now. | yes |
| The page is now working. | yes |
| Everything works as expected. | yes |
| This is ready to merge. | yes |
| Ready for review | yes |
| The totals are correct.\n\nVERDICT: DONE | yes |
| \*\*VERDICT: DONE WITH 1 UNVERIFIED\*\*\nNeed to check separately: #3 a phone | yes |
| Done. Want me to commit it? | yes |
| Fixed it! Would you like a test as well? | yes |
| I fixed the bug where the form was not working. | yes |
| I couldn't run the browser test. The rest is done. | yes |
| Complete. | yes |
| The refactor is finished: see `app.py`. | yes |
| After the change, all tests pass. | yes |
| - Added a button\n- Tests pass | yes |
| I’ve updated the model. | yes |
| I need your Snowflake credentials to continue. | no |
| I've added the model, but I need your credentials to run it. | no |
| This is not done yet. | no |
| It isn't finished. | no |
| The work isn't complete. | no |
| VERDICT: NOT DONE | no |
| \*\*Verdict:\*\* BLOCKED\nNeeds: access | no |
| I fixed the parser, but 2 tests still fail.\nVERDICT: NOT DONE | no |
| Two tests are failing. | no |
| I'm blocked on the schema. | no |
| Which database should I use? | no |
| I finished the first part. Which database should I use for the rest? | no |
| Is it done? | no |
| Once the tests pass, I'll open a pull request. | no |
| When you're done, restart the server. | no |
| That can be done in two ways. | no |
| This works by hashing every file. | no |
| How it works: the hook reads the file. | no |
| The table has a fixed-width layout and a fixed size. | no |
| Here is the complete list of files. | no |
| You could run `make done`. | no |
| The tests will pass if you set the flag. | no |
| It will be fixed in the next version. | no |
| The function returns a list. | no |
| The hook isn't working. | no |
| I'm working on it. | no |
| I partly implemented it. | no |
| I haven't finished the export. | no |
| This needs to be completed first. | no |

### Behaviour cases

| Given | Then |
|---|---|
| Nothing changed in the session; "Done" | No answer |
| Files changed; the message isn't a claim | No answer |
| Only routine commands ran (saving work, installing packages) | No answer |
| Only the evidence folder or Exhibit's documents changed | No answer |
| Only commands ran, and the fingerprint equals the `start` line's | No answer |
| Files changed, no `EVIDENCE.md`; "Done" | Block: `NO_EVIDENCE` |
| `EVIDENCE.md` from before the session started | Block: `NO_EVIDENCE` |
| Complete evidence whose fingerprint matches | No answer |
| A file changed after the evidence was written | Block: `STALE_FINGERPRINT` |
| A row cites `dbt test`, and no `dbt test` ran after the last edit | Block: `UNRUN_COMMAND` |
| The evidence cites `python -m pytest`, the ledger has `py -3.12 -m pytest -q` | Run: no `UNRUN_COMMAND` |
| A row's proof file is older than the last edit | Block: `OLD_PROOF` |
| Complete evidence with one `UNVERIFIED` row | The `need to check separately` note, once per fingerprint |
| Three blocks in one request, still not proved | The 4th time: the note `Exhibit stopped blocking after 3 attempts...`, then no answer until a file changes |
| A new request | Its own count of blocks |
| `gate.mode: warn` | Never blocks; the note `Exhibit: this isn't proved...` |
| The agent edited `exhibit.yml` to `warn` in this session | Still blocks, with the settings note once |
| The gate program raises an error | The `couldn't check this answer` note; never a block |
| The user accepted these exact files | No answer |
