# Accept: the user's way past the stop gate

**Runs on** `UserPromptExpansion` with the matcher `exhibit:accept`, which Claude Code sends only when the **user** types `/exhibit:accept <why>`. So the agent can't accept its own work. The decision is recorded in `docs/testing/accepted/`, where the team can see it through Git. The stop gate trusts only the private ledger.

Do nothing unless `command_name` is `exhibit:accept`. **If anything goes wrong, the user must know**: block with `Exhibit couldn't record this, so nothing was accepted (<error type>: <first 300 characters of the error>).` Never fail silently.

## Steps

`reason` is `command_args` with runs of spaces made one, cut to 500 characters. Use the [stop gate](stop-gate.md)'s definitions of work, unchanged, accepted and problems. Each refusal below is a block, and records nothing.

| In this order | Block with |
|---|---|
| No work, or unchanged | `There's nothing to accept: the agent hasn't changed any project files in this session. Nothing was recorded.` |
| Already accepted | `You've already accepted this work, and no files have changed since. Nothing new was recorded.` |
| No problems | `There's nothing to accept: the evidence is complete. Nothing was recorded.` |
| `reason` has no letter or digit | `Why do you accept it? Type /exhibit:accept followed by why, for example: /exhibit:accept I checked the totals by hand. Nothing was recorded.` |

Otherwise:
1. **Who:** the Git name (`git config user.name`), else `<computer login> (computer login)`, else `unknown`.
2. **Name** the record `<YYYYMMDD-HHMM>-<person>`, where person is the name before any ` (`, in lowercase ASCII, with each run of other characters made `-`, and no `-` at either end (`unknown` if nothing is left). If that name is taken in the folder, add `-2`, `-3` and so on.
3. **Write** `docs/testing/accepted/<name>.json`, with 2-space indents and a new line at the end:

   | Key | Value |
   |---|---|
   | `name` | The record's name |
   | `date` | `YYYY-MM-DD HH:MM` |
   | `by` | Who |
   | `reason` | The reason |
   | `not proved` | Each problem's summary, as a list |
   | `version` | What `git describe --tags --always --dirty` prints, or `""` |
   | `fingerprint` | The current fingerprint |

4. **Add** `accepted` to the ledger, with `fingerprint` and `record` (the name).
5. **Tell both**: the agent `Exhibit recorded the user's decision in docs/testing/accepted/<name>.json. Accepted without proof: <summaries joined with "; ">. It lasts until a project file changes.`, and the user `Exhibit: accepted and recorded in docs/testing/accepted/<name>.json, which is shared through Git. It lasts until a project file changes.`

## Conformance

### Behaviour cases

| Given | Then |
|---|---|
| Files changed and not proved; `/exhibit:accept I checked by hand` | A record with who, when, why and what wasn't proved; then the stop gate lets this work through |
| After accepting, a project file changes | The stop gate acts again |
| `/exhibit:accept` with no reason | Block: asks why; nothing recorded |
| Nothing changed in the session | Block: nothing to accept |
| Accepted twice with no change in between | The second is refused; one record |
| The agent writes a file in `docs/testing/accepted/` itself | Not a decision: the stop gate still acts |
| Writing the record fails | Block: `Exhibit couldn't record this...` |
| Any other command | No answer |
