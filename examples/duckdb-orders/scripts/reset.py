"""Put the demo back to where it started, to try it again.

    python scripts/reset.py          the models and the database go back; .evidence/ and docs/ are kept
    python scripts/reset.py --all    everything goes back, .evidence/ and docs/ included; .venv is kept

Run it in the demo folder that start.py made.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "demo-start"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="also remove .evidence/ and any other change")
    args = parser.parse_args(argv)
    if subprocess.run(["git", "rev-parse", "-q", "--verify", TAG], cwd=str(ROOT),
                      stdout=subprocess.DEVNULL).returncode:
        print("This isn't a demo folder made by start.py: there's no %s tag. Run scripts/start.py first." % TAG,
              file=sys.stderr)
        return 1
    if args.all:
        _run(["git", "reset", "-q", "--hard", TAG])
        _run(["git", "clean", "-q", "-fdx", "-e", ".venv"])
    else:
        _run(["git", "checkout", "-q", TAG, "--", "models", "seeds", "dbt_project.yml"])
        _run(["git", "clean", "-q", "-fd", "models", "seeds"])
    print("Rebuilding the models", flush=True)
    _run([str(_dbt()), "build", "--quiet"])
    kept = "" if args.all else " Earlier evidence and documents are kept."
    print("Back to the start: fct_orders has 1,204 rows." + kept, flush=True)
    return 0


def _dbt():
    if os.name == "nt":
        return ROOT / ".venv" / "Scripts" / "dbt.exe"
    return ROOT / ".venv" / "bin" / "dbt"


def _run(command):
    result = subprocess.run(command, cwd=str(ROOT))
    if result.returncode:
        raise SystemExit("This step failed (exit %d): %s" % (result.returncode, " ".join(command)))


if __name__ == "__main__":
    sys.exit(main())
