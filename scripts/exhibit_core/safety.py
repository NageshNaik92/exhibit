"""Recognise commands and SQL that would change or delete data, so Exhibit never runs them as a check.

Checks must be read-only. Exhibit runs commands in three places: test rounds, captured output in the documents,
and `exhibit.py run`. Each asks reason() first and skips a command that would do harm, saying why. False alarms
are possible and harmless: the user can still run the command by hand. It's a safety net, not a sandbox: a script can
still do anything, so use a login that can only read for checks on real data.
"""
import re
from pathlib import Path

# SQL that writes. Text in single quotes is removed first, so a value like 'drop table' doesn't count.
SQL_WRITES = [
    (r"\bdrop\s+(table|view|schema|database|index|materialized|stage|function|procedure|sequence)\b", "drops a database object"),
    (r"\btruncate\b", "empties a table"),
    (r"\bdelete\s+from\b", "deletes rows"),
    (r"\bupdate\s+[\w.\"`\[\]]+\s+set\b", "changes rows"),
    (r"\binsert\s+(into|overwrite)\b", "adds rows"),
    (r"\bmerge\s+into\b", "changes rows"),
    (r"\balter\s+(table|view|schema|database|index|session)\b", "changes a database object"),
    (r"\bcreate\s+(or\s+replace\s+)?(temp(orary)?\s+|transient\s+)?(table|view|schema|database|index|stage)\b",
     "creates a database object"),
    (r"\b(grant|revoke)\s+\w", "changes permissions"),
    (r"\bcopy\s+into\b", "loads data"),
    (r"\bvacuum\b", "rewrites a table"),
]

# Where a command starts: the beginning, or after ; & | ( or a quote that starts a nested command.
START = r"(?:^|[;&|(\"']\s*|(?:^|\s)(?:sudo|cmd\s+/c|bash\s+-c|sh\s+-c)\s+[\"']?)"
# git and its options before the subcommand, with their values: -C <path> and -c <name=value> (one rule, as the text is
# lowercased), --git-dir <path> and the like; a value can be quoted. Each option can be read only one way, so a long
# or odd command can't make the match slow.
GIT = r"\bgit\s+(?:(?:-c|--git-dir|--work-tree|--namespace|--config-env)\s+(?:\"[^\"]*\"|'[^']*'|[^\s\"']\S*)\s+|-(?!(?:c|-git-dir|-work-tree|-namespace|-config-env)\s)\S+\s+)*"

# Commands that delete, overwrite history or publish. Checked on the whole command, quotes included, so that
# `bash -c "rm -rf x"` is caught too.
COMMANDS = [
    (r"(?<![\w.-])(rm|rmdir|shred|unlink|rimraf|srm)(?=\s)", "deletes files"),
    (START + r"(del|erase|rd|ri)(?=\s)", "deletes files"),  # ri: PowerShell's Remove-Item
    (r"\b(remove-item|clear-content|clear-item)\b", "deletes files"),
    (START + r"(mkfs(\.\w+)?|format|diskpart|fdisk)(?=\s)", "erases a disk"),
    (r"(?<![\w.-])dd\s+[^\n]*\bof=", "overwrites a disk or file"),
    (GIT + r"push\b", "publishes to a remote"),
    (GIT + r"reset\s+[^\n;&|]*--hard\b", "discards changes"),
    (GIT + r"clean\s+[^\n;&|]*-\w*f", "deletes untracked files"),
    (GIT + r"(checkout|restore)(?=\s)[^\n;&|]*(\s--\s|\s\.(?=[\s\"';&|)]|$))", "discards changes"),
    (GIT + r"stash\b(?!\s+(list|show)\b)", "moves or deletes uncommitted changes"),
    (r"\bfind\s[^\n;&|]*\s-delete\b", "deletes files"),
    (r"\b(shutil\.rmtree|os\.(remove|unlink|rmdir|removedirs)|fs\.(rm|rmdir|unlink)(sync)?)\s*\(", "deletes files"),
    (r"\.unlink\s*\(", "deletes files"),
    (r"\b(curl|wget|https?|invoke-restmethod|invoke-webrequest|irm|iwr|gh\s+api)\s[^\n;&|]*"
     r"(-x\s*|--request[\s=]+|--method[\s=]+|-method\s+)[\"']?delete\b", "sends a delete request"),
    (r"\bhttps?\s+(-\S+\s+)*delete\s", "sends a delete request"),
    (r"\bgh\s+(release|repo|issue|run|secret|variable|cache|gist|label)\s+delete\b", "deletes something on GitHub"),
    (r"\bgh\s+(release\s+create|pr\s+merge)\b", "publishes to GitHub"),
    (r"\b(aws|gcloud|az)\s[^\n;&|]*\sdelete(-[\w-]+)?\b", "deletes cloud resources"),
    (GIT + r"branch\s+([^\n;&|]*\s)?(-d|--delete)\b", "deletes a branch"),  # -D too: text is lowercased
    (r"--full-refresh\b", "rebuilds tables from scratch"),
    (r"\bdbt\s+run-operation\b", "runs a macro that may change the warehouse"),
    (r"\b(npm|pnpm|yarn|twine|cargo|gem|poetry)\s+publish\b", "publishes a package"),
    (r"\bterraform\s+(apply|destroy)\b", "changes infrastructure"),
    (r"\bkubectl\s+(delete|apply|replace|drain)\b", "changes a cluster"),
    (r"\bdocker\s+(rm|rmi|system\s+prune|volume\s+(rm|prune)|image\s+prune)\b", "deletes containers or images"),
    (r"(?<![\w.-])(dropdb|dropuser)(?=\s)", "drops a database"),
]


# Commands that write to files. Checked outside quoted text, after searches, which only look for these words.
WRITES = [
    (START + r"(tee|touch|truncate|mv|move|patch)(?=\s)", "writes to files"),
    (START + r"sed\s(?:[^\n;&|]*\s)?-[a-z]*i", "changes a file in place"),
    (r"\b(set-content|add-content|out-file|move-item|rename-item|new-item)\b", "writes to files"),
]
# Code run with -c or -e that writes a file. Checked on the whole command, quotes included.
CODE_WRITES = [
    (r"\bopen\s*\([^)]*,\s*(?:mode\s*=\s*)?[\"'][rb]*[wax]", "writes to files"),
    (r"\.write_(text|bytes)\s*\(|\.(write|append)file(sync)?\s*\(", "writes to files"),
]
# Output sent into a file. Where it goes to nothing, or to another stream, nothing is written.
REDIRECT = re.compile(r"(?<![-=<>])(?:\d|&)?>{1,2}(?!&)\s*(\"[^\"]*\"|'[^']*'|[^\s;&|()<>]+)")
SINKS = re.compile(r"^(?:/dev/(?:null|stdout|stderr)|nul|\$null|con)$", re.I)
QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'[^']*'", re.S)
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^\s*\3\s*$", re.S | re.M)

# These look for text, so SQL words in what they look for don't run.
SEARCHES = re.compile(r"\s*(grep|egrep|rg|git\s+grep|findstr|select-string)\s[^|;&]*$", re.I)
RUNS_CODE = re.compile(r"\b(python[\d.]*|py|node|ruby|perl)(\.exe)?[\"']?\s(.*\s)?(-c|-e)\s", re.I | re.S)
ARGUMENT = re.compile(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"", re.S)
SQL_FILE = re.compile(r"[^\s\"'=<>|;&]+\.sql\b", re.I)


def reason(command, root=None):
    """Return why a command would change or delete data, or None if it looks read-only.

    With root, SQL files that the command names are read too.
    """
    if not isinstance(command, str):
        return None
    text = command.lower()
    for pattern, why in COMMANDS:
        if re.search(pattern, text):
            return why
    if SEARCHES.match(command):
        return None
    why = _writes(command, text)
    if why:
        return why
    for sql in _sql_in(command):
        why = sql_writes(sql)
        if why:
            return why
    return _sql_file_writes(command, root) if root is not None else None


def _writes(command, text):
    """Return why a command writes to a file, or None. Quoted text is data, such as SQL with a >, so it's left out."""
    bare = QUOTED.sub('""', HEREDOC.sub(r"\1", command)).lower()
    bare = re.sub(r"\$\(\([^)]*\)\)", " ", bare)  # arithmetic, where > compares
    for pattern, why in WRITES:
        if re.search(pattern, bare):
            return why
    for target in REDIRECT.findall(bare):
        if not SINKS.match(target.strip("\"'")):
            return "sends output into a file"
    if RUNS_CODE.search(command):
        for pattern, why in CODE_WRITES:
            if re.search(pattern, text):
                return why
    return None


def _sql_in(command):
    """Return the parts of a command that could be SQL: what's outside quotes, and each quoted argument.

    Quotes around an argument belong to the shell, as in psql -c 'DROP TABLE t'. Quotes inside one belong to the SQL.
    """
    parts = [ARGUMENT.sub(" ", command)]
    for single, double in ARGUMENT.findall(command):
        parts.append(single or double)
    if RUNS_CODE.search(command):
        parts += [re.sub(r"[\"']", " ", part) for part in parts]  # a string in the code can be SQL that it runs
    return parts


def _sql_file_writes(command, root):
    """A .sql file given to a database tool is SQL that it runs."""
    if re.match(r"\s*(dbt|cat|type|less|head|tail|wc|git|diff|sqlfluff)\b", command, re.I):
        return None
    for name in SQL_FILE.findall(command):
        path = Path(root) / name
        try:
            why = sql_writes(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else None
        except OSError:
            why = None
        if why:
            return "%s (in %s)" % (why, name)
    return None


def sql_writes(sql):
    """Return why SQL text would change data, or None if it only reads."""
    text = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S)
    text = re.sub(r"'(?:[^']|'')*'", "''", text).lower()
    for pattern, why in SQL_WRITES:
        if re.search(pattern, text):
            return why
    return None


def refusal(command, root=None):
    """Return the message for a command Exhibit won't run as a check, or None if it may run."""
    why = reason(command, root)
    if why is None:
        return None
    return ("Exhibit doesn't run this, because it %s. Checks must only read. If it's safe, the user can run it by hand."
            % why)
