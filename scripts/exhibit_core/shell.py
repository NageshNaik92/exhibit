"""Run a project's own commands."""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

SHELL_WORDS = {"cd", "echo", "set", "test", "[", "export", "if", "for", "call", "source", ".", "exit", "type"}
# What the shell prints when a program isn't found: cmd.exe, then bash and dash (/bin/sh).
NOT_FOUND = re.compile(r"^'([^']+)' is not recognized as an internal or external command,"
                       r"|^(?:\S*/)?(?:sh|bash|dash)(?:: line \d+|: \d+)?: ([^\s:]+): (?:command )?not found$", re.M)


def execute(root, command, timeout):
    """Run a command from the repo root. Return (output, exit code).

    The exit code is None if the command took too long and was stopped. Python writes no .pyc files, which would
    change tracked files and the project's state.
    """
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    with tempfile.TemporaryFile() as file:
        process = subprocess.Popen(
            _with_this_python(command), shell=True, cwd=str(root), start_new_session=os.name != "nt",
            stdin=subprocess.DEVNULL, stdout=file, stderr=subprocess.STDOUT, env=env,
        )
        try:
            code = process.wait(timeout)
        except subprocess.TimeoutExpired:
            stop(process)
            code = None
        except BaseException:
            stop(process)
            raise
        file.seek(0)
        output = file.read()
    output = output.decode("utf-8", "replace").replace("\r\n", "\n")
    missing = not_found(command, output) if code not in (None, 127, 9009) else None
    if missing:  # a pipe or & gives another program's exit code, which can be 0
        code = 9009 if os.name == "nt" else 127
        output = output.rstrip("\n") + "\nExhibit: %s wasn't found, so this counts as exit code %d.\n" % (missing, code)
    return output, code


def not_found(command, output):
    """Return the program the shell couldn't find, if the command itself runs it, else None.

    A command with || has its own fallback, so its exit code stands.
    """
    if "||" in command:
        return None
    runs = {_program(part).lower() for part in re.split(r"\||&&?|;", command) if part.strip()}
    for match in NOT_FOUND.finditer(output):
        program = match.group(1) or match.group(2)
        if program.lower() in runs:
            return program
    return None


def _program(part):
    match = re.match(r'\s*(?:"([^"]+)"|(\S+))', part)
    return match.group(1) or match.group(2)


def is_missing(root, command, code):
    """Return True if the command failed because its program isn't installed."""
    if code not in (1, 127, 9009):
        return False
    match = re.match(r'"([^"]+)"|(\S+)', _with_this_python(command))
    program = match.group(1) or match.group(2)
    if program in SHELL_WORDS:
        return False
    if "/" in program or "\\" in program:
        return not (Path(root) / program).exists()
    return shutil.which(program) is None


def tidy(root, output):
    """Remove colour codes and this computer's private paths, so that it can be shared."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", output)
    for path, short in ((str(root), "."), (str(Path.home()), "~")):
        text = text.replace(path, short).replace(path.replace("\\", "/"), short)
    return text


def stop(process):
    """Stop a process and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def _with_this_python(command):
    # "python" may be missing, or only a placeholder on Windows, so use this Python.
    return re.sub(r"^python3?(?=\s)", lambda _: '"%s"' % sys.executable, command)
