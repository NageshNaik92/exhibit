#!/usr/bin/env python3
"""Exhibit command-line entry point."""
import sys

if __name__ == "__main__" and sys.argv[1:] == ["hook"]:
    # Claude Code runs this around tool calls, before edits too, so load nothing else first.
    from exhibit_core import hookio
    sys.exit(hookio.main())

import argparse
import contextlib
import datetime
import io
import json
import re
from pathlib import Path

from exhibit_core import __version__, agents, browser, checks, ci, config, githooks, init, projectdocs, rounds, tasks, testdocs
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
    verdict = tasks.verdict_line(task) if (task / "EVIDENCE.md").is_file() else None
    if verdict:
        print(verdict)
    return 1 if problems else 0


def cmd_start(args, root):
    _, text = tasks.start(root, " ".join(args.title), args.by, small=args.small)
    print(text)
    return 0


def cmd_baseline(args, root):
    return _checks(lambda: checks.baseline(root, args.task, args.timeout))


def cmd_verify(args, root):
    def documents():
        if not config.documents_on(root) or not (testdocs.folder_of(root) / testdocs.FILES[testdocs.REQUIREMENTS]).is_file():
            return [], True
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            code = _docs_sync(root, args.timeout, args.again, with_round=args.full)
        return shown.getvalue().rstrip("\n").split("\n"), code == 0
    return _checks(lambda: checks.verify(root, args.task, args.timeout, documents, args.again))


def cmd_results(args, root):
    return _checks(lambda: checks.results(root, args.result, args.task))


def _checks(action):
    try:
        text, fine = action()
    except tasks.TaskError as error:
        print(error, file=sys.stderr)
        return 2
    print(text)
    return 0 if fine else 1


def cmd_run(args, root):
    words = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not words:
        print("Give the command after --, for example: exhibit.py run keys -- dbt show --inline \"select 1\"", file=sys.stderr)
        return 2
    try:
        text, code = tasks.run_check(root, args.name, tasks.command_line(words), args.task, args.timeout, args.report,
                                    again=args.again)
    except tasks.TaskError as error:
        print(error, file=sys.stderr)
        return 2
    print(text)
    return code


def cmd_recheck(args, root):
    try:
        text, same = tasks.recheck(root, args.task, args.again, args.timeout)
    except tasks.TaskError as error:
        print(error, file=sys.stderr)
        return 2
    print(text)
    return 0 if same else 1


def cmd_ci(args, root):
    lines, passed = ci.check(root, args.recheck, not args.no_unverified, args.timeout)
    print("\n".join(lines))
    return 0 if passed else 1


def cmd_finish(args, root):
    try:
        print(tasks.finish(root, args.task))
    except tasks.TaskError as error:
        print(error, file=sys.stderr)
        return 2
    return 0


def cmd_precommit(args, root):
    lines, code = githooks.precommit(root)
    if lines:
        print("\n".join(lines), file=sys.stderr if code else sys.stdout)
    return code


def cmd_prepush(args, root):
    lines, code = githooks.prepush(root, args.timeout)
    print("\n".join(lines), file=sys.stderr if code else sys.stdout)
    return code


def cmd_hooks(args, root):
    names = [args.only] if args.only else list(githooks.NAMES)
    lines = githooks.install(root, names) if args.action == "install" else githooks.remove(root, names)
    print("\n".join(lines))
    return 0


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
    record = _round(root, args)
    return 1 if testdocs.round_counts(record)[1] else 0


def _round(root, args):
    """Run a round. Show every case only with --verbose: the totals and what didn't pass are what matter."""
    shown = (lambda line: print(line, flush=True)) if getattr(args, "verbose", False) else (lambda line: None)
    record = rounds.run_round(root, args.only, args.by, args.app_version, args.note, args.timeout, progress=shown,
                              again=getattr(args, "again", False))
    if record["round"] is None:
        print("Round not run again: nothing has changed since round %s, so its results still hold. To run it anyway, "
              "add --again." % record["same_as"])
        return record
    if not getattr(args, "verbose", False):
        for item in record["results"]:
            if item["Result"] == "FAIL" or (item["Result"] == "NOT RUN" and item["Recorded by"] == testdocs.COMMAND):
                print("%-8s %s  %s" % (item["Result"], item["Test case"], item["Actual result"]))
        manual = [item["Test case"] for item in record["results"] if item["Result"] == "NOT RUN"
                  and item["Recorded by"] != testdocs.COMMAND]
        if manual:
            print("Manual, not run: %d (%s)" % (len(manual), _ranges(manual)))
    print("Round %s: %d passed, %d failed, %d not run." % ((record["round"],) + testdocs.round_counts(record)))
    return record


def _ranges(ids):
    """TC-001, TC-002, TC-003, TC-007 becomes TC-001 to TC-003, TC-007."""
    numbers = sorted(int(i.split("-")[1]) for i in ids if re.match(r"TC-\d+$", i))
    parts, start = [], None
    for i, n in enumerate(numbers):
        if start is None:
            start = n
        if i + 1 == len(numbers) or numbers[i + 1] != n + 1:
            parts.append("TC-%03d" % start if start == n else "TC-%03d to TC-%03d" % (start, n))
            start = None
    return ", ".join(parts + [i for i in ids if not re.match(r"TC-\d+$", i)])


def cmd_docs_sync(args, root):
    """Everything the documents need after a change, in one command: capture, build, round and check."""
    return _docs_sync(root, args.timeout, args.again)


def _docs_sync(root, timeout, again, with_round=True):
    """Without the round, as a quick verify does, the documents are still captured, built and checked."""
    failed = False
    try:
        projectdocs.capture(root, 60)
    except testdocs.DocsError as error:
        print("Capture: %s" % error)
        failed = True
    changes, rebuilt = testdocs.build(root)
    done = ([testdocs.WORKBOOK] if rebuilt else []) + projectdocs.build(root)
    if testdocs.load(root).cases and not with_round:
        print("Test round: not run. verify checks the change; verify --full, or the pre-push hook, runs every test case.")
    elif testdocs.load(root).cases:
        args = argparse.Namespace(only=[], by=None, app_version=None, note="", timeout=timeout, again=again)
        record = _round(root, args)
        failed = failed or testdocs.round_counts(record)[1] > 0
        done = sorted(set(done) | {testdocs.WORKBOOK})
    print("Documents updated: %s." % ", ".join(done) if done else "The documents were already up to date.")
    problems, notes = [a + b for a, b in zip(testdocs.check(root), projectdocs.check(root))]
    for problem in problems:
        print("Problem: %s" % problem)
    for note in notes:
        print("Note: %s" % note)
    if not problems:
        print("The project documents are complete and up to date.")
    return 1 if failed or problems else 0


def cmd_docs_result(args, root):
    result = {"pass": "PASS", "fail": "FAIL", "not-run": "NOT RUN"}[args.result.lower()]
    name = testdocs.set_result(root, args.case, result, args.actual, args.by or rounds.user_name(root),
                               datetime.date.today().isoformat(), args.note, args.round)
    print("%s is %s in round %s." % (args.case, result, name))
    return 0


def cmd_docs_retire(args, root):
    notes = testdocs.retire(root, args.id, args.reason, args.by or rounds.user_name(root), datetime.date.today().isoformat())
    print("%s is retired." % args.id.upper())
    for note in notes:
        print("Note: %s" % note)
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

    command = commands.add_parser("start", help="start a task: its folder, who it's for, the team's rules and a CRITERIA.md outline")
    command.add_argument("title", nargs="+", help="a short name for the task")
    command.add_argument("--by", help="the user's name, if it isn't the Git name; add (from chat) or (from profile)")
    command.add_argument("--small", action="store_true", help="a small change to code only: at most 3 files, no data or UI")
    command.set_defaults(run=cmd_start)

    command = commands.add_parser("baseline", help="before the first edit: run the checks CRITERIA.md marks [baseline]")
    command.add_argument("--task", help="task folder (default: the latest)")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed for each check")
    command.set_defaults(run=cmd_baseline)

    command = commands.add_parser("verify", help="after the last edit: run every check in CRITERIA.md, update the documents "
                                                 "and write EVIDENCE.md")
    command.add_argument("--task", help="task folder (default: the latest)")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed for each check")
    command.add_argument("--again", action="store_true", help="run every check even if nothing has changed since it last ran")
    command.add_argument("--full", action="store_true", help="also run every test case in a recorded round")
    command.set_defaults(run=cmd_verify)

    command = commands.add_parser("results", help="say what the checks you had to read show, and write EVIDENCE.md")
    command.add_argument("result", nargs="+", help="such as '3 PASS 1,204 rows before and after' or '4 UNVERIFIED no phone here'")
    command.add_argument("--task", help="task folder (default: the latest)")
    command.set_defaults(run=cmd_results)

    command = commands.add_parser("run", help="run a read-only check and save its output with the exit code in the task folder")
    command.add_argument("name", help="a short name for the saved file, such as keys")
    command.add_argument("command", nargs=argparse.REMAINDER, help="-- then the command")
    command.add_argument("--task", help="task folder (default: the latest)")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed")
    command.add_argument("--report", help="the JUnit XML file the command writes, to record its test counts (dbt's is read anyway)")
    command.add_argument("--again", action="store_true", help="run it even if nothing has changed since it last ran")
    command.set_defaults(run=cmd_run)

    command = commands.add_parser("recheck", help="list a task's saved checks; with --run, run the safe ones again and compare")
    command.add_argument("task", nargs="?", help="task folder (default: the latest)")
    command.add_argument("--run", dest="again", action="store_true", help="run them again; exits 1 if any result is different")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed for each")
    command.set_defaults(run=cmd_recheck)

    command = commands.add_parser("finish", help="print the fingerprint and an EVIDENCE.md outline with a row per criterion")
    command.add_argument("task", nargs="?", help="task folder (default: the latest)")
    command.set_defaults(run=cmd_finish)

    command = commands.add_parser("ci", help="in CI: exits 1 unless committed evidence is valid and matches these files")
    command.add_argument("--recheck", action="store_true", help="also run the saved checks again and compare")
    command.add_argument("--no-unverified", action="store_true", help="fail if any criterion is UNVERIFIED")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed for each check with --recheck")
    command.set_defaults(run=cmd_ci)

    command = commands.add_parser("hooks", help="install or remove Git's pre-commit and pre-push hooks, only when the user asks")
    command.add_argument("action", choices=("install", "remove"))
    command.add_argument("--only", choices=githooks.NAMES, help="just this one")
    command.set_defaults(run=cmd_hooks)

    commands.add_parser("precommit", help="the pre-commit hook: exits 1 if the agent changed files after its evidence"
                        ).set_defaults(run=cmd_precommit)

    command = commands.add_parser("prepush", help="the pre-push hook: runs every automated test case without recording a round")
    command.add_argument("--timeout", type=int, default=900, help="seconds allowed for each")
    command.set_defaults(run=cmd_prepush)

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
    command.add_argument("--verbose", action="store_true", help="show every test case, not only those that didn't pass")
    command.add_argument("--again", action="store_true", help="run every test command even if nothing has changed since the last round")
    command.set_defaults(run=cmd_docs_round)

    command = actions.add_parser("sync", help="after a change: capture, build, run a round and check, in one step")
    command.add_argument("--timeout", type=int, default=rounds.TIMEOUT, help="seconds allowed for each test command")
    command.add_argument("--again", action="store_true", help="run every test command even if nothing has changed since the last round")
    command.set_defaults(run=cmd_docs_sync)

    command = actions.add_parser("result", help="record a manual result without opening the workbook")
    command.add_argument("case", metavar="TC-001")
    command.add_argument("result", type=str.lower, choices=["pass", "fail", "not-run"])
    command.add_argument("--actual", required=True, help="what happened")
    command.add_argument("--by", help="who tested it (default: your Git name)")
    command.add_argument("--note", default="", help="anything else worth recording")
    command.add_argument("--round", help="round to record it in (default: the latest with this test case)")
    command.set_defaults(run=cmd_docs_result)

    command = actions.add_parser("retire", help="retire a test case or requirement that no longer applies, and say why")
    command.add_argument("id", metavar="TC-001")
    command.add_argument("reason", help="why it no longer applies")
    command.add_argument("--by", help="who retired it (default: your Git name)")
    command.set_defaults(run=cmd_docs_retire)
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
