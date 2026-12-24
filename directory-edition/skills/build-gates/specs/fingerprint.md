# The fingerprint: did the files change after the checks?

**The command** `fingerprint` prints 64 lowercase hex characters, or `UNAVAILABLE`. The ledger, stop gate and accept gate use the same function. Only the files count, not the commit, so committing them doesn't change it. Exhibit's own records don't count either.

## What doesn't count

Paths, from the root with forward slashes, that start with any of these:

```text
.evidence/  docs/.gitignore  exhibit.yml  exhibit.yaml  exhibit.json  exhibit.local.yml  docs/testing/
docs/architecture/Architecture.  docs/architecture/images/  docs/deployment/Deployment.  docs/deployment/images/
```

If `exhibit.yml` sets another `evidence_dir`, add that folder (with a `/` at the end) too.

## In a Git repo

If there's a `.git` at or above the root, but `git rev-parse --is-inside-work-tree` fails, the fingerprint is `UNAVAILABLE`: a repo Git can't read must not be mistaken for a plain folder. Run every Git command with `GIT_OPTIONAL_LOCKS=0`, standard input and error kept apart, and a 10-second limit; any failure makes it `UNAVAILABLE`.

1. `git ls-files --stage -z`: each entry gives a mode, a content hash and a path.
2. `git diff-files --raw --no-renames -z`: for each change, a deleted file (`D`) is dropped; any other status but `U` marks the path changed, with its new mode.
3. `git ls-files --others --exclude-standard -z`: each untracked path is changed, with mode `100644`, or `100755` if it's executable (not on Windows), or `120000` for a link.
4. For each changed path that counts, work out its content hash: a link hashes its target as Git does (`blob <length>\0<target>`, SHA-1); a folder (another repo) takes `git rev-parse HEAD` there; a path with a new line in it, or that isn't a file, is `unreadable`; every other file goes to one `git hash-object --stdin-paths` call, so line endings are treated as a commit treats them. If it doesn't return one hash per file, it's `UNAVAILABLE`.
5. Sort by path, as bytes. For each path that counts, add to one SHA-256: the path, the mode, then the content hash, each as bytes and each preceded by its length in decimal and a `:`.

`git hash-object` without `-w` writes nothing. None of these commands changes the repo.

## Outside Git

Walk the folder, sorted, skipping `.git`, `node_modules`, `target` and `.venv` folders and the paths that don't count. For each file, take (path from the root, size, modified time in nanoseconds), stopping at 20,000 files. Sort them, and add each one's text form, written as `('src/app.py', 1234, 1702450200123456789)` (the path in single quotes), to one SHA-256 the same way, with its length and a `:` first.

## Matching

A recorded fingerprint matches if, in lowercase, it's 12 to 64 hex characters and the current one starts with it. `UNAVAILABLE` never matches.

## Conformance

### Match cases

| Recorded | Current | Match? |
|---|---|---|
| 06958ecca913 | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | yes |
| 06958ECCA9133CA2 | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | yes |
| 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | yes |
| 06958ecca91 | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | no |
| 16958ecca913 | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | no |
| UNAVAILABLE | 06958ecca9133ca2193bba39bf2421f2ede6ad8e74fbb341dd5bb0175414a711 | no |
| 06958ecca913 | UNAVAILABLE | no |

### Behaviour cases

| Given | Then |
|---|---|
| Run twice with nothing changed | The same fingerprint |
| A file's content changes | A different fingerprint |
| A file is committed, with no other change | The same fingerprint |
| Only line endings change, and Git normalises them | The same fingerprint |
| A new file Git doesn't ignore | A different fingerprint |
| A new file Git ignores | The same fingerprint |
| A file in `.evidence/` or `docs/testing/` changes | The same fingerprint |
| A file is deleted | A different fingerprint |
| A file becomes executable (not on Windows) | A different fingerprint |
| `.git` exists but Git can't read it | `UNAVAILABLE` |
| Not a Git repo | A fingerprint from paths, sizes and times |
