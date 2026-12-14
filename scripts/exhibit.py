#!/usr/bin/env python3
"""Exhibit command-line entry point."""
import argparse
import datetime
import sys
from pathlib import Path

from exhibit_core import __version__, rounds, testdocs
from exhibit_core.evidence import validate_task
from exhibit_core.fingerprint import MIN_LENGTH, UNAVAILABLE, fingerprint_details
from exhibit_core.paths import evidence_dir, latest_task, repo_root
from exhibit_core.report import render_latest, render_pr


def cmd_fingerprint(args, root):
    value, partial = fingerprint_details(root)
    if partial:
        print("note: partial, because this folder has too many files", file=sys.stderr)
    print(value[:MIN_LENGTH] if args.short and value != UNAVAILABLE else value)
    return 0


def cmd_report(args, root):
    print(render_pr(root) if args.pr else render_latest(root))
    return 0


def cmd_validate(args, root):
    task = Path(args.task_dir) if args.task_dir else latest_task(evidence_dir(root))
    if task is None or not task.is_dir():
        print("No task folder found%s." % (": " + args.task_dir if args.task_dir else ""), file=sys.stderr)
        return 2
    problems = validate_task(task)
    for problem in problems:
        print("%s: %s" % (problem.code, problem.message))
    if not problems:
        print("No problems found in %s." % task.name)
    return 1 if problems else 0


def cmd_docs_init(args, root):
    created = testdocs.init(root)
    testdocs.build(root)
    print("%s: created %s." % (testdocs.FOLDER, ", ".join(created)) if created else "%s is already set up." % testdocs.FOLDER)
    return 0


def cmd_docs_build(args, root):
    changes, rebuilt = testdocs.build(root)
    for change in changes:
        print("Read from the workbook: %s" % change)
    print("%s/%s %s." % (testdocs.FOLDER, testdocs.WORKBOOK, "rebuilt" if rebuilt else "is already up to date"))
    return 0


def cmd_docs_check(args, root):
    problems, notes = testdocs.check(root)
    for problem in problems:
        print("Problem: %s" % problem)
    for note in notes:
        print("Note: %s" % note)
    if not problems:
        print("The test documents are complete and up to date.")
    return 1 if problems else 0


def cmd_docs_round(args, root):
    if args.dry_run:
        for case in rounds.choose(testdocs.load(root), args.only):
            print("%s  %s: %s" % (case["ID"], case["Type"], case["Steps or command"]))
        return 0
    record = rounds.run_round(root, args.only, args.by, args.app_version, args.note, args.timeout,
                              progress=lambda line: print(line, flush=True))
    print("Round %s: %d passed, %d failed, %d not run." % ((record["round"],) + testdocs.round_counts(record)))
    return 1 if testdocs.round_counts(record)[1] else 0


def cmd_docs_result(args, root):
    result = {"pass": "PASS", "fail": "FAIL", "not-run": "NOT RUN"}[args.result.lower()]
    name = testdocs.set_result(root, args.case, result, args.actual, args.by or rounds.user_name(root),
                               datetime.date.today().isoformat(), args.note, args.round)
    print("%s is %s in round %s." % (args.case, result, name))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="exhibit", description="Proof your agent actually did it.")
    parser.add_argument("--version", action="version", version="exhibit " + __version__)
    commands = parser.add_subparsers(dest="command", metavar="<command>")

    command = commands.add_parser("fingerprint", help="print a fingerprint of the current files")
    command.add_argument("--short", action="store_true", help="print only the first 12 characters")
    command.set_defaults(run=cmd_fingerprint)

    command = commands.add_parser("report", help="show the latest evidence")
    command.add_argument("--pr", action="store_true", help="format it for a pull request")
    command.set_defaults(run=cmd_report)

    command = commands.add_parser("validate", help="check a task's evidence; exits 1 if there are problems")
    command.add_argument("task_dir", nargs="?", help="task folder (default: the latest)")
    command.set_defaults(run=cmd_validate)

    docs = commands.add_parser("docs", help="test requirements, test cases and test rounds")
    actions = docs.add_subparsers(dest="action", metavar="<action>")
    actions.required = True
    actions.add_parser("init", help="create docs/testing/; safe to repeat").set_defaults(run=cmd_docs_init)
    actions.add_parser("build", help="read changes from the workbook, then rebuild it").set_defaults(run=cmd_docs_build)
    actions.add_parser("check", help="exit 1 if anything is missing, broken or out of date").set_defaults(run=cmd_docs_check)

    command = actions.add_parser("round", help="run the test cases and record a test round")
    command.add_argument("--only", nargs="+", default=[], metavar="TC-001", help="run only these test cases")
    command.add_argument("--by", help="who is testing (default: your Git name)")
    command.add_argument("--app-version", help="version being tested (default: from Git)")
    command.add_argument("--note", default="", help="a note about this round")
    command.add_argument("--timeout", type=int, default=rounds.TIMEOUT, help="seconds allowed for each command")
    command.add_argument("--dry-run", action="store_true", help="list the test cases without running them")
    command.set_defaults(run=cmd_docs_round)

    command = actions.add_parser("result", help="record a manual result without opening the workbook")
    command.add_argument("case", metavar="TC-001")
    command.add_argument("result", type=str.lower, choices=["pass", "fail", "not-run"])
    command.add_argument("--actual", required=True, help="what happened")
    command.add_argument("--by", help="who tested it (default: your Git name)")
    command.add_argument("--note", default="", help="anything else worth recording")
    command.add_argument("--round", help="round to record it in (default: the latest with this test case)")
    command.set_defaults(run=cmd_docs_result)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # Windows may default to an older encoding
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        return args.run(args, repo_root(Path.cwd()))
    except testdocs.DocsError as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
