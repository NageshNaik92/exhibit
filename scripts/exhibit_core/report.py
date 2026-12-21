"""Show the latest evidence, for a person or for a pull request."""
import subprocess

from . import accepted, limits
from .evidence import parse_evidence, validate_task
from .fingerprint import UNAVAILABLE, fingerprint, matches
from .paths import _created, evidence_dir, task_dirs

NO_EVIDENCE = "No evidence yet for this repo."


def render_latest(root):
    task, newer = _latest_with_evidence(root)
    decision = accepted.for_current_files(root)
    if task is None:
        return "\n\n".join([NO_EVIDENCE] + ([_decision(decision)] if decision else []))
    text = (task / "EVIDENCE.md").read_text(encoding="utf-8-sig", errors="replace").rstrip()
    lines = [text, "", "Task folder: %s" % _relative(root, task)]
    lines.append("Fingerprint matches: %s" % _fingerprint_status(root, parse_evidence(task / "EVIDENCE.md")))
    if newer:
        lines.append("Newer task without evidence: %s" % _relative(root, newer))
    lines += ["Problem: %s" % p.message for p in validate_task(task)]
    reached = _reached(root, task)
    if reached:
        lines += ["Limits reached since this task began:"] + ["- " + text for text in reached]
    if decision:
        lines.append(_decision(decision))
    return "\n".join(lines)


def render_pr(root):
    task, _ = _latest_with_evidence(root)
    decision = accepted.for_current_files(root)
    if task is None:
        return "\n\n".join([NO_EVIDENCE] + (["**%s**" % _decision(decision)] if decision else []))
    evidence = parse_evidence(task / "EVIDENCE.md")
    results = [row.result for row in evidence.rows]
    lines = [
        "**%s** · %d passed, %d failed, %d unverified" % (
            evidence.verdict or "NO VERDICT",
            results.count("PASS"), results.count("FAIL"), results.count("UNVERIFIED"),
        ),
        "",
    ] + evidence.table_lines
    problems = validate_task(task)
    if problems:
        lines += ["", "**Problems with this evidence**", ""] + ["- " + p.message for p in problems]
    status = _fingerprint_status(root, evidence)
    if status != "yes":
        lines += ["", "Fingerprint matches: %s" % status]
    reached = _reached(root, task)
    if reached:
        lines += ["", "**Limits reached**", ""] + ["- " + text for text in reached]
    if decision:
        lines += ["", "**%s**" % _decision(decision)]
    proofs = list(dict.fromkeys(path for row in evidence.rows for path in row.proof_paths))
    if proofs:
        lines += ["", "<details>", "<summary>Proof files (%d)</summary>" % len(proofs), ""]
        lines += _proof_list(root, task, proofs)
        lines += ["", "</details>"]
    return "\n".join(lines)


def _reached(root, task):
    """What Exhibit's limits did since the task folder was made. Folder names only keep the minute, so from its start."""
    return limits.reached(root, _created(task))


def _decision(record):
    return "Accepted without full proof by %s on %s: %s" % (record["by"], record["date"], record["reason"])


def _latest_with_evidence(root):
    """Return (newest task with evidence, newest task if it is a later one)."""
    tasks = task_dirs(evidence_dir(root))
    for task in tasks:
        if (task / "EVIDENCE.md").is_file():
            return task, (tasks[0] if tasks[0] != task else None)
    return None, None


def _fingerprint_status(root, evidence):
    if evidence.fingerprint in (None, UNAVAILABLE):
        return "unknown (none was recorded)"
    current = fingerprint(root)
    if current == UNAVAILABLE:
        return "unknown (the current one is unavailable)"
    return "yes" if matches(evidence.fingerprint, current) else "no (files changed after the checks)"


def _proof_list(root, task, proofs):
    """Link the files that are in Git. The rest exist only on this computer."""
    shared = _tracked(root, task)
    lines, private = [], False
    for proof in proofs:
        path = "%s/%s" % (_relative(root, task), proof)
        if path in shared:
            lines.append("- [%s](%s)" % (proof, path))
        else:
            lines.append("- `%s`" % proof)
            private = True
    if private:
        lines += ["", "Files without a link aren't in Git. They're on the author's computer."]
    return lines


def _tracked(root, task):
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z", "--", _relative(root, task)],
            cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return set(out.decode("utf-8", "replace").split("\0"))


def _relative(root, path):
    return path.relative_to(root).as_posix()
