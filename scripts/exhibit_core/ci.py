"""Check the evidence that came with a pull request. It reads files only, unless it's asked to run the checks again."""
from pathlib import Path

from . import config, tasks
from .evidence import expected_verdict, parse_evidence, validate_task
from .fingerprint import UNAVAILABLE, _git_output, _split, GitError, fingerprint, matches
from .paths import evidence_dir


def check(root, recheck=False, allow_unverified=True, timeout=900):
    """Return (lines, passed)."""
    root = Path(root)
    folder = evidence_dir(root)
    committed = _committed(root, folder)
    if not committed:
        why = ("exhibit.yml has commit_evidence: false, so task folders aren't shared. Set it to true and take the two marked "
               "lines out of %s/.gitignore" % folder.name) if not config.settings(root)[0]["commit_evidence"] else (
               "commit the task folder in %s/ with the change" % folder.name)
        return ["No evidence in this commit: %s." % why], False
    current = fingerprint(root)
    if current == UNAVAILABLE:
        return ["The files can't be fingerprinted. Check out the repo with Git."], False
    fresh = [task for task in committed if matches(parse_evidence(task / "EVIDENCE.md").fingerprint, current)]
    if not fresh:
        return ["The evidence is out of date: no task folder was checked against these files. The latest is %s. Run "
                "exhibit.py verify after the last change, and commit the result. If the branch was merged with another since, "
                "verify the merged files." % committed[0].name], False
    task = fresh[0]
    lines, passed = ["Evidence: %s" % task.name], True
    for problem in validate_task(task):
        lines.append("%s: %s" % (problem.code, problem.message))
        passed = False
    evidence = parse_evidence(task / "EVIDENCE.md")
    for row in evidence.rows:
        lines.append("#%d %s: %s" % (row.num, row.result, row.criterion))
    verdict = expected_verdict(evidence.rows) if evidence.rows else "NOT DONE"
    if evidence.verdict == "BLOCKED":
        verdict = "BLOCKED"
    lines.append("VERDICT: %s" % verdict)
    if verdict != "DONE" and not (allow_unverified and verdict.endswith("UNVERIFIED")):
        passed = False
    if passed and recheck:
        text, same = tasks.recheck(root, task, run=True, timeout=timeout)
        lines.append(text)
        passed = same
    return lines, passed


def _committed(root, folder):
    """Task folders whose EVIDENCE.md Git tracks, the newest first."""
    relative = folder.relative_to(root).as_posix()
    try:
        names = [n.decode("utf-8", "replace") for n in _split(_git_output(root, "ls-files", "-z", "--", relative))]
    except GitError:
        return []
    found = {(root / n).parent for n in names if n.endswith("/EVIDENCE.md") and (root / n).is_file()}
    return sorted(found, key=lambda path: path.name, reverse=True)
