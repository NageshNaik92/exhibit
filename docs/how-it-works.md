# How Exhibit works

Exhibit has two parts:
- **The skill**, a set of instructions every agent can follow.
- **In Claude Code, two hooks**, which the agent can't skip.

The [architecture document](architecture/Architecture.md) has the full design.

## One task, start to finish

```mermaid
sequenceDiagram
  actor You
  participant Agent
  participant Files as .evidence/ and docs/
  participant Hooks as Hooks (Claude Code)
  You->>Agent: Add total item value to fct_orders
  Agent->>Files: CRITERIA.md: what "done" means, before any edit
  Agent->>Files: q/00-baseline.csv: the table as it is
  Agent->>Agent: makes the change
  Hooks-->>Files: the ledger records each command and edit
  Agent->>Files: runs each check after the last edit and saves the output
  Agent->>Files: EVIDENCE.md: one row per criterion, and the verdict
  Agent->>Files: updates the test cases, architecture and deployment documents
  Agent->>Hooks: "Done"
  Hooks->>Hooks: Is it proved?
  alt proved
    Hooks-->>You: the answer, the evidence table and the verdict
  else not proved
    Hooks-->>Agent: sent back with the reason
  end
```

## The six steps

The skill tells the agent to work through these steps for any task that changes files:

1. **Freeze the criteria.** Before the first edit, it writes numbered criteria to `CRITERIA.md`, each one checkable by someone else. For a change to a table, it adds the data criteria: row count, a unique and non-null key, and keys that match the source.
2. **Record the baseline.** For a data change, it saves the table's row count, key counts and columns before changing anything. "Before" can't be recovered afterwards.
3. **Do the work.**
4. **Verify fresh.** After the last edit, it runs a check for each criterion and saves the raw output. Results from before the last edit don't count.
5. **Write the evidence.** `EVIDENCE.md` has one row per criterion: the check, `PASS`, `FAIL` or `UNVERIFIED` with the reason, and where the proof is. It also has a fingerprint of the project's files at that moment.
6. **Take the verdict from the rows.** The agent doesn't choose the verdict. Any `FAIL` makes it `NOT DONE`, and any `UNVERIFIED` makes it `DONE WITH N UNVERIFIED`. It's `DONE` only when every row is `PASS`.

Along the way, it adds requirements and test cases to the project's documents and runs them. It also updates the architecture and deployment documents when the change affects them.

## What enforces it

| Part | What it does | Where |
|---|---|---|
| The skill | Tells the agent the method. An agent can skip instructions, so on its own this is guidance | Every agent |
| `exhibit.py` | Does what an agent shouldn't do from memory: fingerprints the files, checks the evidence, runs test rounds, takes screenshots, and builds the Excel and Word files | Every agent that can run Python |
| The ledger hook | After each tool call, records the command or edit. Claude Code runs it, not the agent | Claude Code |
| The stop gate | When the agent says it's done, checks that the evidence is complete and still matches the files. Each command the evidence cites must have run after the last edit, the verdict must agree with the rows, and the documents must be up to date. If not, the agent is sent back with the reason, up to three times | Claude Code |
| `/exhibit:accept` | Your override: accepts the work as it is, with your reason, recorded in `docs/testing/accepted/` | Claude Code |

Nothing is enforced in other agents: they follow the skill as they would any instructions. See [compatibility](compatibility.md).

## What it doesn't do

- It doesn't plan your work, write tests first or review code. Use your own method for that, or superpowers. See [Exhibit with superpowers](with-superpowers.md).
- It doesn't connect to your database. The agent runs read-only queries with the tools your project already uses.
- It isn't proof against an agent that sets out to deceive. It catches skipped steps and overconfidence.
