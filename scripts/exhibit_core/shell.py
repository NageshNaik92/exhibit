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
                       r"|^(?:\S*/)?(?:sh|bash|dash)(?:: line \d+|: \d+)?: ([^\s:]+): (?:command )?not found$"
                       r"|^(?:\S+ ?: )?The term '([^']+)' is not recognized as (?:the|a) name of a cmdlet", re.M)
WINDOWS = os.name == "nt"
SHELLS = ("bash", "powershell")  # shell: in exhibit.yml. Without it, checks run in cmd.exe on Windows and sh elsewhere
# PowerShell gives 1 for any failure: keep the program's own exit code, as the other shells do.
POWERSHELL_END = "\nif (-not $?) { exit [Math]::Max(1, [int]$LASTEXITCODE) }\nexit [int]$LASTEXITCODE"


class ShellMissing(Exception):
    pass


def chosen(root):
    """The shell exhibit.yml chooses for checks, or None for the system's."""
    from .config import settings
    return settings(root)[0].get("shell")


def _argv(name, command):
    """The program and arguments that run the command in the chosen shell. Raises ShellMissing."""
    if name == "bash":
        found = _bash()
        if not found:
            raise ShellMissing("exhibit.yml says shell: bash, but bash isn't on this computer")
        return [found, "-c", command]
    found = shutil.which("pwsh") or shutil.which("powershell")
    if not found:
        raise ShellMissing("exhibit.yml says shell: powershell, but PowerShell isn't on this computer")
    return [found, "-NoProfile", "-NonInteractive", "-Command", "$global:LASTEXITCODE = 0\n" + command + POWERSHELL_END]


def _bash():
    """bash, and on Windows the one that comes with Git, never WSL's, which runs in another system."""
    if not WINDOWS:
        return shutil.which("bash")
    git = shutil.which("git")
    if git:
        here = Path(git).resolve().parent
        for folder in (here.parent, here.parent.parent):
            if (folder / "bin" / "bash.exe").is_file():
                return str(folder / "bin" / "bash.exe")
    found = shutil.which("bash")
    return found if found and not re.search(r"system32|windowsapps", found, re.I) else None


def cmd_path_notes(root, checks):
    """Warn about checks that cmd.exe can't start: an unquoted program path with a /, such as ./node_modules/.bin/vite."""
    if not WINDOWS or chosen(root):
        return []
    notes = []
    for check in checks:
        bad = [part.split()[0] for part in re.split(r"\||&&?|;", check.command) if part.strip()
               and not part.strip().startswith('"') and "/" in part.split()[0] and "://" not in part.split()[0]]
        if bad:
            notes.append("Note: %s runs %s, which cmd.exe can't start with a / in its path. Write it with \\, or set "
                         "shell: bash in exhibit.yml." % (", ".join("#%d" % n for n in check.numbers), bad[0]))
    return notes


def execute(root, command, timeout):
    """Run a command from the repo root. Return (output, exit code).

    The exit code is None if the command took too long and was stopped. Python writes no .pyc files, which would
    change tracked files and the project's state.
    """
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    name = chosen(root)
    try:
        run = _argv(name, _with_this_python(command, name)) if name else _with_this_python(command)
    except ShellMissing as error:
        return "Exhibit: %s. Change shell: in exhibit.yml, or remove it.\n" % error, 9009 if WINDOWS else 127
    with tempfile.TemporaryFile() as file:
        process = subprocess.Popen(
            run, shell=not name, cwd=str(root), start_new_session=os.name != "nt",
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
        program = match.group(1) or match.group(2) or match.group(3)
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


def _with_this_python(command, name=None):
    # "python" may be missing, or only a placeholder on Windows, so use this Python. PowerShell runs a quoted path
    # only after &, and bash reads \ as an escape.
    path = sys.executable.replace("\\", "/") if name == "bash" else sys.executable
    return re.sub(r"^python3?(?=\s)", lambda _: ('& "%s"' if name == "powershell" else '"%s"') % path, command)
