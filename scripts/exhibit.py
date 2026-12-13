#!/usr/bin/env python3
"""Exhibit command-line entry point."""
import argparse
import sys
from pathlib import Path

from exhibit_core import __version__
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
    return args.run(args, repo_root(Path.cwd()))


if __name__ == "__main__":
    sys.exit(main())
