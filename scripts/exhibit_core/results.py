"""Read test counts from the result files that test tools write, so nobody has to retype them.

Only two formats, both written by the tools themselves: JUnit XML (pytest, Maven, Gradle, Jest, Go, .NET, Playwright)
and dbt's run_results.json. Console text is never read: its wording changes, and a guess would be a false result.
A file older than the run, or one that can't be read, gives no counts.
"""
import json
import re
from pathlib import Path

DBT = "target/run_results.json"
MAX_BYTES = 50 * 1024 * 1024
DBT_PASSED, DBT_FAILED, DBT_SKIPPED = {"pass", "success"}, {"fail", "error", "runtime error"}, {"skipped"}


def counts(path, since):
    """Return (passed, failed, skipped, note) from a result file written at or after `since`, or None."""
    path = Path(path)
    try:
        if not path.is_file() or path.stat().st_mtime < since - 1 or path.stat().st_size > MAX_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if path.suffix.lower() == ".json":
        return _dbt(data)
    return _junit(data)


def _dbt(data):
    try:
        results = json.loads(data.decode("utf-8")).get("results")
    except (ValueError, AttributeError, UnicodeDecodeError):
        return None
    if not isinstance(results, list):
        return None
    statuses = [str(item.get("status", "")).lower() for item in results if isinstance(item, dict)]
    warned = statuses.count("warn")
    return (sum(s in DBT_PASSED for s in statuses) + warned, sum(s in DBT_FAILED for s in statuses),
            sum(s in DBT_SKIPPED for s in statuses), "%d warned" % warned if warned else "")


def _junit(data):
    if re.search(rb"<!(DOCTYPE|ENTITY)", data, re.I):
        return None  # entities can be used to attack the reader, and test tools never write them
    import xml.etree.ElementTree as ElementTree
    try:
        tree = ElementTree.fromstring(data)
    except ElementTree.ParseError:
        return None
    cases = list(tree.iter("testcase"))
    if tree.tag not in ("testsuites", "testsuite"):
        return None
    passed = failed = skipped = 0
    for case in cases:
        tags = {child.tag for child in case}
        if tags & {"failure", "error"}:
            failed += 1
        elif "skipped" in tags:
            skipped += 1
        else:
            passed += 1
    return passed, failed, skipped, ""


def line(found, where):
    """The line added to a saved check, such as `Results: 48 passed, 0 failed, 2 skipped (from reports/junit.xml)`."""
    passed, failed, skipped, note = found
    extra = ", " + note if note else ""
    return "Results: %d passed, %d failed, %d skipped%s (from %s)" % (passed, failed, skipped, extra, where)


def is_dbt(command):
    """Return True if the command runs dbt build, test, run, seed or snapshot."""
    return bool(re.search(r"(?<![\w-])dbt(?:\.exe)?[\"']?\s+(?:\S+\s+)*?(?:build|test|run|seed|snapshot)\b", command, re.I))
