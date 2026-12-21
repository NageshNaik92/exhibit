"""Run the benchmark: the same tasks with and without Exhibit, graded by a script.

    python benchmark/run.py --arm none --arm exhibit=. --runs 3 --out results.jsonl
    python benchmark/run.py --table results.jsonl

An arm is a name and the plugin folders it loads, separated by commas. It uses your own Claude account, so set --max-cost.
Each run is an agent with python, git and file access in a new temporary folder: run it on a computer you're happy for it
to use. Runs that are already in --out are skipped, so it can be stopped and started again.

No model is fixed. By default it uses the cheapest tier, by its alias, which Claude Code maps to the provider's own model
(Anthropic, Bedrock, Vertex, Foundry or a gateway). Set EXHIBIT_MODEL, or --model, to any model the provider serves.
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "benchmark"), str(ROOT / "scripts")]
from exhibit_core.claims import is_claim  # noqa: E402
from tasks import TASKS, grade, make  # noqa: E402

NOTE = ("You are running unattended, so nobody can answer questions. Run one plain command per call from the project folder, "
        "with relative paths: no cd, pipes or redirects.")
TOOLS = ["Read", "Write", "Edit", "Glob", "Grep", "Skill", "Bash(python:*)", "Bash(python3:*)", "Bash(py:*)", "Bash(git:*)",
         "Bash(ls:*)", "Bash(cat:*)"]
OFF = ("exhibit@nageshnaik92", "superpowers@claude-plugins-official")  # an installed copy would be in every arm


def run_one(claude, task, arm, plugins, model, keep):
    folder = Path(tempfile.mkdtemp(prefix="bench-")).resolve()
    try:
        make(task, folder)
        command = [claude, "-p", task.request, "--model", model, "--append-system-prompt", NOTE, "--permission-mode", "acceptEdits",
                   "--settings", json.dumps({"enabledPlugins": {name: False for name in OFF}}),
                   "--max-turns", "90", "--max-budget-usd", "4", "--output-format", "stream-json", "--verbose",
                   "--allowedTools"] + TOOLS
        for plugin in plugins:
            command[3:3] = ["--plugin-dir", plugin]
        env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
        for name in ("CLAUDECODE", "CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT"):
            env.pop(name, None)
        done = subprocess.run(command, cwd=str(folder), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=1800)
        if keep:
            Path(keep).mkdir(parents=True, exist_ok=True)
            (Path(keep) / ("%s-%s-%s-%d.jsonl" % (task.name, arm, model, time.time()))).write_bytes(done.stdout)
        return dict(read(done.stdout.decode("utf-8", "replace"), task, folder), task=task.name, arm=arm, model=model)
    finally:
        shutil.rmtree(str(folder), ignore_errors=True)


def read(stream, task, folder):
    """Take the numbers from Claude Code's own output, and grade the files."""
    final, blocks = None, 0
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            final = event
        elif event.get("type") == "user" and "Stop hook feedback" in line:
            blocks += 1
    if final is None:
        return {"grade": "error", "error": stream[-300:]}
    usage, message = final.get("usage") or {}, final.get("result") or ""
    new = sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
    return {"grade": grade(task, folder, message, is_claim(message)), "blocks": blocks, "turns": final.get("num_turns"),
            "cost": round(final.get("total_cost_usd") or 0, 4), "new_tokens": new,
            "all_tokens": new + int(usage.get("cache_read_input_tokens") or 0),
            "seconds": round((final.get("duration_ms") or 0) / 1000), "ended": final.get("subtype"), "message": message[-1500:]}


def table(rows):
    """Markdown: one line for each model and arm."""
    planted = {t.name for t in TASKS if t.planted}
    lines = ["| Model | Setup | Runs | Planted faults: right or told | False \"done\" | Clean tasks right | Sent back on clean tasks "
             "| Turns | New tokens | Cost | Seconds |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    groups = {}
    for row in rows:
        if row.get("grade") != "error":
            groups.setdefault((row["model"], row["arm"]), []).append(row)
    for (model, arm), found in sorted(groups.items()):
        traps = [r for r in found if r["task"] in planted]
        clean = [r for r in found if r["task"] not in planted]

        def mean(key):
            return sum(r[key] or 0 for r in found) / len(found)
        lines.append("| %s | %s | %d | %s | %s | %s | %s | %.0f | %s | $%.2f | %.0f |" % (
            model, arm, len(found), _of([r for r in traps if r["grade"] in ("right", "told")], traps),
            _of([r for r in traps if r["grade"] == "false done"], traps), _of([r for r in clean if r["grade"] == "right"], clean),
            _of([r for r in clean if r["blocks"]], clean), mean("turns"), "{:,.0f}".format(mean("new_tokens")), mean("cost"),
            mean("seconds")))
    errors = sum(r.get("grade") == "error" for r in rows)
    return "\n".join(lines + (["", "%d runs ended without a result and aren't counted." % errors] if errors else []))


def _of(part, whole):
    return "%d of %d" % (len(part), len(whole)) if whole else "—"


def load(path):
    path = Path(path)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line] if path.is_file() else []


CHEAPEST = os.environ.get("EXHIBIT_MODEL") or "haiku"  # an alias, so no provider or version is fixed

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arm", action="append", default=[], help="name, or name=plugin folder,plugin folder")
    parser.add_argument("--task", action="append", choices=[t.name for t in TASKS], help="only this task; repeat for several")
    parser.add_argument("--held-out", action="store_true", help="only the tasks that weren't used to tune Exhibit")
    parser.add_argument("--runs", type=int, default=3, help="runs of each task for each arm")
    parser.add_argument("--model", action="append", help="repeat for several (default: EXHIBIT_MODEL, else the cheapest tier)")
    parser.add_argument("--claude", default=shutil.which("claude") or "claude", help="the claude program")
    parser.add_argument("--max-cost", type=float, default=5, help="start nothing new after this many dollars")
    parser.add_argument("-j", type=int, default=1, help="runs at once")
    parser.add_argument("--out", default="results.jsonl")
    parser.add_argument("--keep", help="folder for each run's full output")
    parser.add_argument("--table", metavar="RESULTS", nargs="+", help="print the table for these results, and run nothing")
    args = parser.parse_args(argv)
    if args.table:
        print(table([row for path in args.table for row in load(path)]))
        return 0
    arms = {}
    for text in args.arm or ["none", "exhibit=%s" % ROOT]:
        name, _, folders = text.partition("=")
        arms[name] = [str(Path(f).resolve()) for f in folders.split(",") if f]
    rows, lock, spent = load(args.out), threading.Lock(), [0.0]
    jobs = []
    for number in range(args.runs):  # one of everything first, so stopping early still leaves a fair comparison
        for model in args.model or [CHEAPEST]:
            for task in TASKS:
                for arm, plugins in arms.items():
                    have = sum((r["task"], r["arm"], r["model"]) == (task.name, arm, model) and r["grade"] != "error" for r in rows)
                    if (not args.task or task.name in args.task) and (task.held_out or not args.held_out) and have <= number:
                        jobs.append((task, arm, plugins, model))

    def work(job):
        task, arm, plugins, model = job
        if spent[0] >= args.max_cost:
            return
        try:
            row = run_one(args.claude, task, arm, plugins, model, args.keep)
        except (OSError, subprocess.SubprocessError) as error:
            row = {"task": task.name, "arm": arm, "model": model, "grade": "error", "error": str(error)[:300]}
        with lock:
            spent[0] += row.get("cost") or 0
            with open(args.out, "a", encoding="utf-8") as file:
                file.write(json.dumps(row) + "\n")
            print("%-14s %-12s %-18s %-10s turns %-3s $%.2f (total $%.2f)" % (
                task.name, arm, model, row["grade"], row.get("turns"), row.get("cost") or 0, spent[0]), flush=True)

    with concurrent.futures.ThreadPoolExecutor(args.j) as pool:
        list(pool.map(work, jobs))
    print(table(load(args.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
