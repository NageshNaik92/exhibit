"""Shared test helpers."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts" / "exhibit.py"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))


def temp_dir(test):
    folder = Path(tempfile.mkdtemp()).resolve()
    test.addCleanup(shutil.rmtree, str(folder), True)
    return folder


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return path


def git(folder, *args):
    command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(command + list(args), cwd=str(folder), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def temp_repo(test):
    """A repo with one commit: app.py, image.bin and a .gitignore."""
    repo = temp_dir(test)
    git(repo, "init", "-q")
    write(repo / "app.py", "print(1)\n")
    write(repo / "image.bin", b"\x00\x01\x02")
    write(repo / ".gitignore", "ignored.txt\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    return repo


def cli(folder, *args):
    return subprocess.run(
        [sys.executable, str(CLI)] + list(args), cwd=str(folder),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
    )
