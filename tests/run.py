"""Run every test module, some at a time, each in its own Python. The same tests as unittest discover, in less time.

    python tests/run.py [-j 4] [-v]

Prints each module that fails in full, then the totals. Exits 1 if any test fails. Modules already pass side by side:
each test works in its own temporary folder.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Longest first, so that no slow module starts last. Any not listed run after these.
SLOW = ("test_rounds", "test_benchmark", "test_browser", "test_lean", "test_replay", "test_tasks", "test_testdocs")


def run(module, verbose):
    started = time.time()
    done = subprocess.run([sys.executable, "-m", "unittest", "tests." + module] + (["-v"] if verbose else []),
                          cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = done.stdout.decode("utf-8", "replace")
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    skipped = re.search(r"skipped=(\d+)", text)
    return module, done.returncode, int(ran.group(1)) if ran else 0, int(skipped.group(1)) if skipped else 0, text, \
        time.time() - started


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("-j", type=int, default=4, help="modules at once (default 4)")
    parser.add_argument("-v", action="store_true", help="name every test")
    args = parser.parse_args(argv)
    found = sorted(path.stem for path in (ROOT / "tests").glob("test_*.py"))
    found.sort(key=lambda name: SLOW.index(name) if name in SLOW else len(SLOW))
    started = time.time()
    with ThreadPoolExecutor(max_workers=max(1, args.j)) as pool:
        results = list(pool.map(lambda module: run(module, args.v), found))
    failed = [result for result in results if result[1] != 0]
    for module, _, _, _, text, _ in (results if args.v else failed):
        print("=== %s\n%s" % (module, text.rstrip("\n")))
    tests, skipped = sum(r[2] for r in results), sum(r[3] for r in results)
    print("-" * 70)
    print("Ran %d tests in %.3fs, %d modules, %d at a time" % (tests, time.time() - started, len(results), args.j))
    print("\nFAILED (modules: %s)" % ", ".join(r[0] for r in failed) if failed else
          "\nOK" + (" (skipped=%d)" % skipped if skipped else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
