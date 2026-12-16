"""Set up the Exhibit demo in a folder of its own, ready to try.

    python scripts/start.py ~/exhibit-demo

It copies this demo to the folder, makes it a Git repo of its own, sets it up for Exhibit with the
project documents in docs/, installs dbt-duckdb in .venv and builds the models. Then it prints the
line that starts Claude Code there.
Needs Python 3.11 or later and Git. The same script works on Windows, macOS and Linux.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parents[1]
EXHIBIT = DEMO.parents[1]
# Left behind: what a build or an earlier run made in this folder
SKIP = shutil.ignore_patterns(".venv", "target", "logs", "dbt_packages", "dev.duckdb*", ".evidence", "docs",
                              "__pycache__", "*.pyc")
TAG = "demo-start"
# Only the demo's first commit uses this name: your own Git name is used for everything after it
AUTHOR = ["-c", "user.name=Exhibit demo", "-c", "user.email=demo@example.invalid"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", help="where to put the demo, for example ~/exhibit-demo. It must be new or empty.")
    args = parser.parse_args(argv)
    target = Path(os.path.expanduser(args.folder)).resolve()

    problem = _problem(target)
    if problem:
        print(problem, file=sys.stderr)
        return 1

    print("Copying the demo to %s" % target, flush=True)
    shutil.copytree(str(DEMO), str(target), ignore=SKIP, dirs_exist_ok=True)
    _setup_exhibit(target)
    _run(["git", "init", "-q"], target)
    # Keep the files exactly as they are, without a line-ending warning for each one on Windows
    _run(["git", "config", "core.autocrlf", "false"], target)
    _run(["git", "add", "-A"], target)
    _run(["git"] + AUTHOR + ["commit", "-q", "-m", "Demo starting point"], target)
    _run(["git", "tag", TAG], target)

    print("Installing dbt-duckdb in .venv (this takes a minute)", flush=True)
    _run([sys.executable, "-m", "venv", ".venv"], target)
    _run([str(venv_tool(target, "python")), "-m", "pip", "install", "-q", "--disable-pip-version-check",
          "-r", "requirements.txt"], target)

    print("Building the models", flush=True)
    _run([str(venv_tool(target, "dbt")), "build", "--quiet"], target)
    print("\nReady. fct_orders has one row per order: 1,204 rows.\n", flush=True)
    print("Start Claude Code in the demo with dbt on its PATH:\n", flush=True)
    print("    " + launch_line(target, _plugin()))
    print("\nThen follow DEMO.md. To start the demo again: python scripts/reset.py", flush=True)
    return 0


def _problem(target):
    if sys.version_info < (3, 11):
        return ("dbt-duckdb needs Python 3.11 or later, and this is %d.%d. Run this script with a newer Python, "
                "for example py -3.12 on Windows or python3.12 elsewhere." % sys.version_info[:2])
    if shutil.which("git") is None:
        return "Git isn't on the PATH. Install it from https://git-scm.com and try again."
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        return "%s already exists and isn't empty. Choose a new folder." % target
    if target == DEMO or DEMO in target.parents:
        return "Choose a folder outside the Exhibit repo, so the demo is a Git repo of its own."
    return None


def _setup_exhibit(target):
    """Run Exhibit's own init, as a user would: it keeps exhibit.yml, keeps the evidence out of Git and starts the
    project documents in docs/, so the agent updates them rather than starting them."""
    script = EXHIBIT / "scripts" / "exhibit.py"
    if script.is_file():
        _run([sys.executable, str(script), "init"], target)


def _plugin():
    return EXHIBIT if (EXHIBIT / ".claude-plugin" / "plugin.json").is_file() else None


def venv_tool(root, name):
    if os.name == "nt":
        return root / ".venv" / "Scripts" / (name + ".exe")
    return root / ".venv" / "bin" / name


def launch_line(target, plugin, windows=None):
    """One line to paste: go to the demo, put .venv's tools first on the PATH, start Claude Code."""
    windows = os.name == "nt" if windows is None else windows
    flag = ' --plugin-dir "%s"' % plugin if plugin else ""
    if windows:
        return 'cd "%s"; $env:PATH = "$PWD\\.venv\\Scripts;$env:PATH"; claude%s' % (target, flag)
    return 'cd "%s" && PATH="$PWD/.venv/bin:$PATH" claude%s' % (target, flag)


def _run(command, cwd):
    result = subprocess.run(command, cwd=str(cwd))
    if result.returncode:
        raise SystemExit("This step failed (exit %d): %s" % (result.returncode, " ".join(command)))


if __name__ == "__main__":
    sys.exit(main())
