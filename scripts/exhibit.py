#!/usr/bin/env python3
"""Exhibit command-line entry point."""
import argparse
import datetime
import json
import sys
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:] == ["hook"]:
    # Claude Code runs this after every tool call, so don't spend time loading the rest.
    from exhibit_core import hookio
    sys.exit(hookio.main())

from exhibit_core import __version__, agents, browser, config, init, projectdocs, rounds, testdocs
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


def cmd_init(args, root):
    for line in init.init(root, share_evidence=args.share_evidence, docs=not args.no_docs):
        print(line)
    return 0


def cmd_config(args, root):
    try:
        path = config.find(root)
        config.load(root)
    except config.ConfigError as error:
        print("Problem: %s" % error)
        print("Until it's fixed, Exhibit uses its default settings.")
        return 1
    values, _ = config.settings(root)
    print("%s is valid." % path.name if path else "There's no exhibit.yml, so Exhibit uses its default settings.")
    print("Evidence folder: %s (%s)" % (values["evidence_dir"], "shared through Git" if values["commit_evidence"] else "private"))
    print("Stop gate: %s, sending a request back at most %d times" % (values["gate"]["mode"],
                                                                         values["gate"]["max_blocks_per_request"]))
    return 0


def cmd_docs_init(args, root):
    created = testdocs.init(root) + projectdocs.init(root)
    testdocs.build(root)
    projectdocs.build(root)
    print("Created in docs/: %s." % ", ".join(created) if created else "The project documents are already set up.")
    return 0


def cmd_docs_build(args, root):
    changes, rebuilt = testdocs.build(root)
    for change in changes:
        print("Read from the workbook: %s" % change)
    done = ([testdocs.WORKBOOK] if rebuilt else []) + projectdocs.build(root, args.overwrite)
    print("Rebuilt: %s." % ", ".join(done) if done else "The project documents are already up to date.")
    return 0


def cmd_docs_check(args, root):
    problems, notes = [a + b for a, b in zip(testdocs.check(root), projectdocs.check(root))]
    for problem in problems:
        print("Problem: %s" % problem)
    for note in notes:
        print("Note: %s" % note)
    if not problems:
        print("The project documents are complete and up to date.")
    return 1 if problems else 0


def cmd_docs_capture(args, root):
    if args.dry_run:
        for name, line, command in projectdocs.captures(root):
            print("%s.md, line %d: %s" % (name, line, command))
        return 0
    projectdocs.capture(root, args.timeout, progress=lambda line: print("Captured %s" % line, flush=True))
    projectdocs.build(root)
    return 0


def cmd_shot(args, root):
    try:
        about = browser.screenshot(args.url, args.out, args.click, args.wait, args.viewport, args.full)
    except browser.BrowserError as error:
        print("No screenshot: %s." % error, file=sys.stderr)
        return 1
    print("Saved %s (%d x %d)." % ((args.out,) + about["size"]))
    print("Title: %s\nAddress: %s\nStarts with: %s" % (about["title"], about["url"], about["text"]))
    print("Now open the picture and look at it.")
    return 0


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


def cmd_agents_facts(args, root):
    found = agents.facts(root)
    print(json.dumps(found, indent=2) if args.json else agents.render_facts(found))
    return 0


def cmd_agents_check(args, root):
    if not (root / args.file).is_file():
        print("There's no %s. To write one, start from: exhibit.py agents facts" % args.file, file=sys.stderr)
        return 2
    findings = agents.check(root, args.file)
    print(agents.render_check(findings, args.file))
    return 1 if any(f.problem for f in findings) else 0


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

    command = commands.add_parser("init", help="set up this project: exhibit.yml, .gitignore and the documents; safe to repeat")
    command.add_argument("--share-evidence", action="store_true", help="share the task folders through Git (raw logs never are)")
    command.add_argument("--no-docs", action="store_true", help="don't create the project documents")
    command.set_defaults(run=cmd_init)

    commands.add_parser("config", help="check exhibit.yml and show the settings in use; exits 1 if it has a problem"
                        ).set_defaults(run=cmd_config)

    command = commands.add_parser("shot", help="take a screenshot with an installed Chrome, Edge or Chromium")
    command.add_argument("url", help="web address or .html file")
    command.add_argument("out", help="where to save it, ending in .png")
    command.add_argument("--click", action="append", default=[], metavar="SELECTOR", help="click this first; repeat for several clicks")
    command.add_argument("--wait", metavar="SELECTOR", help="wait until this is visible, after any clicks")
    command.add_argument("--viewport", choices=sorted(browser.VIEWPORTS), default="desktop")
    command.add_argument("--full", action="store_true", help="the whole page, not only what fits on the screen")
    command.set_defaults(run=cmd_shot)

    instructions = commands.add_parser("agents", help="the agent instructions file, AGENTS.md: facts to write it from, "
                                                     "and a check that it still matches the project")
    actions = instructions.add_subparsers(dest="action", metavar="<action>")
    actions.required = True
    command = actions.add_parser("facts", help="the project's commands, languages, folders, rules and documents")
    command.add_argument("--json", action="store_true", help="print JSON")
    command.set_defaults(run=cmd_agents_facts)
    command = actions.add_parser("check", help="report what's out of date in AGENTS.md; exits 1 if there are problems")
    command.add_argument("file", nargs="?", default=agents.NAME, help="the file to check (default: AGENTS.md)")
    command.set_defaults(run=cmd_agents_check)

    docs = commands.add_parser("docs", help="the project documents: testing, architecture and deployment")
    actions = docs.add_subparsers(dest="action", metavar="<action>")
    actions.required = True
    actions.add_parser("init", help="create whatever is missing; safe to repeat").set_defaults(run=cmd_docs_init)

    command = actions.add_parser("build", help="read changes from the workbook, then rebuild the Excel and Word files")
    command.add_argument("--overwrite", action="store_true", help="replace Word files that were changed by hand")
    command.set_defaults(run=cmd_docs_build)

    command = actions.add_parser("capture", help="rerun the commands shown in the documents and update their output")
    command.add_argument("--timeout", type=int, default=60, help="seconds allowed for each command")
    command.add_argument("--dry-run", action="store_true", help="list the commands without running them")
    command.set_defaults(run=cmd_docs_capture)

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
