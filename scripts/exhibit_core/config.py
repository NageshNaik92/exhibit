"""Read the team's rules from exhibit.yml, or exhibit.json.

Only a small, plain part of YAML is read, so that Exhibit needs nothing installed:
maps nested by two spaces, lists of `- item` or `- key: value`, lists written as
[a, b], comments, quoted strings, numbers, true and false. Anything else is an error
that names the line.

The scripts use only evidence_dir, commit_evidence, shell, reuse, documents and the gate's settings. The
agent reads the rest of the file itself, as the skill tells it to.
"""
import json
import re
from pathlib import Path, PurePosixPath

NAMES = ("exhibit.yml", "exhibit.yaml", "exhibit.json")
LOCAL = "exhibit.local.yml"  # one person's choice of skills, kept out of Git
DEFAULTS = {"evidence_dir": ".evidence", "commit_evidence": False, "gate": {"mode": "block", "max_blocks_per_request": 3},
            "limits": {"same_failure": 5, "tool_calls": 400, "tokens": 0}, "rounds": {"keep": 5, "parallel": 4},
            "shell": None, "reuse": [], "documents": True}
SKILL_NAME = r"[A-Za-z0-9][\w.-]{0,63}(?::[A-Za-z0-9][\w.-]{0,63})?\Z"
SKILLS = ("verify", "ui", "data")
MODES = ("block", "warn")
MOST_BLOCKS = 8  # Claude Code stops asking after 8 anyway

KEY = re.compile(r"([A-Za-z_][\w.-]*)\s*:(?:\s+(.*))?$")
NUMBER = re.compile(r"-?\d+(\.\d+)?$")


class ConfigError(Exception):
    def __init__(self, line, message, name="exhibit.yml"):
        self.line, self.message, self.name = line, message, name
        super().__init__("%s, line %d: %s" % (name, line, message) if line else "%s: %s" % (name, message))


# --- Finding and checking the file -----------------------------------------

def find(root):
    """Return the config file, or None. Two of them is an error."""
    found = [Path(root) / name for name in NAMES if (Path(root) / name).is_file()]
    if len(found) > 1:
        raise ConfigError(0, "there's also %s. Keep only one of them." % found[1].name, found[0].name)
    return found[0] if found else None


def load(root):
    """Return the whole file as a dict, or {} if there's none. Raises ConfigError."""
    path = find(root)
    if path is None:
        return {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigError(0, "can't be read (%s)" % error, path.name)
    if path.suffix == ".json":
        try:
            data = json.loads(text)
        except ValueError as error:
            raise ConfigError(getattr(error, "lineno", 0), "isn't valid JSON (%s)" % getattr(error, "msg", error), path.name)
    else:
        try:
            data = parse(text)
        except ConfigError as error:
            raise ConfigError(error.line, error.message, path.name)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(1, "must be a list of settings, such as gate: and data:", path.name)
    _check(data, path.name)
    return data


def settings(root):
    """Return (settings the scripts use, problem or None). A bad file never stops anything: the defaults are used."""
    try:
        data = load(root)
    except ConfigError as error:
        return _defaults(), str(error)
    gate = dict(DEFAULTS["gate"], **(data.get("gate") or {}))
    return {"evidence_dir": data.get("evidence_dir", DEFAULTS["evidence_dir"]),
            "commit_evidence": data.get("commit_evidence", DEFAULTS["commit_evidence"]),
            "gate": gate, "limits": dict(DEFAULTS["limits"], **(data.get("limits") or {})),
            "rounds": dict(DEFAULTS["rounds"], **(data.get("rounds") or {})), "shell": data.get("shell"),
            "reuse": data.get("reuse") or [], "documents": data.get("documents", True)}, None


def local_skills(root):
    """Return (one person's `skills:` from exhibit.local.yml, problem or None). It can't change anything else."""
    path = Path(root) / LOCAL
    if not path.is_file():
        return {}, None
    try:
        data = parse(path.read_text(encoding="utf-8-sig")) or {}
        if not isinstance(data, dict) or set(data) - {"skills"}:
            raise ConfigError(0, "can only hold skills:. The rest are the team's settings, in exhibit.yml", LOCAL)
        _check_skills(data.get("skills"), LOCAL)
        return data.get("skills") or {}, None
    except (OSError, UnicodeDecodeError, ConfigError) as error:
        return {}, getattr(error, "message", str(error))


def _check_skills(skills, name):
    if skills is None:
        return
    if not isinstance(skills, dict) or set(skills) - set(SKILLS):
        raise ConfigError(0, "skills can hold %s" % ", ".join("%s:" % s for s in SKILLS), name)
    for activity, value in skills.items():
        if value is not None and not (isinstance(value, str) and re.match(SKILL_NAME, value)):
            raise ConfigError(0, "skills.%s must be exhibit, or a skill's name such as my-plugin:browser-check" % activity, name)


def documents_on(root):
    """False when the team turned the project documents off: nothing in docs/ is made, updated or checked."""
    return settings(root)[0]["documents"] is not False


def evidence_dir_name(root):
    """The evidence folder, relative to the root, with forward slashes. Never raises."""
    return settings(root)[0]["evidence_dir"]


def _defaults():
    return json.loads(json.dumps(DEFAULTS))


def _check(data, name):
    """Check the settings that the scripts use. The agent checks the rest as it reads them."""
    def fail(message):
        raise ConfigError(0, message, name)

    if "version" in data and data["version"] != 1:
        fail("version must be 1")
    if "evidence_dir" in data:
        folder = data["evidence_dir"]
        parts = PurePosixPath(str(folder).replace("\\", "/")).parts if isinstance(folder, str) else ()
        if (not parts or parts[0] in ("/", "..") or ".." in parts or re.match(r"[A-Za-z]:", parts[0])
                or parts[0] in (".git", "docs")):
            fail("evidence_dir must be a folder inside the project, such as .evidence")
        data["evidence_dir"] = "/".join(p for p in parts if p != ".")
    if "commit_evidence" in data and not isinstance(data["commit_evidence"], bool):
        fail("commit_evidence must be true or false")
    if "documents" in data and not isinstance(data["documents"], bool):
        fail("documents must be true or false. false: Exhibit makes, updates and checks nothing in docs/")
    reuse = data.get("reuse")
    if reuse is not None and not (isinstance(reuse, list) and all(
            isinstance(entry, dict) and set(entry) == {"check", "reads"} and isinstance(entry["check"], str)
            and entry["check"].strip() and isinstance(entry["reads"], list) and entry["reads"]
            and all(isinstance(read, str) and read.strip() for read in entry["reads"]) for entry in reuse)):
        fail("reuse must be a list of - check: <the command, as CRITERIA.md writes it> with reads: [<the files it reads>]")
    if data.get("shell") is not None and data["shell"] not in ("bash", "powershell"):
        fail("shell must be bash or powershell: where checks run. Without it, they run in cmd.exe on Windows and sh "
             "elsewhere")
    if "mask" in data:
        patterns = data["mask"]
        if not isinstance(patterns, list) or not all(isinstance(p, str) and p for p in patterns):
            fail("mask must be a list of regular expressions, such as ['[\\w.+-]+@[\\w-]+\\.[\\w.]+']")
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as error:
                fail("mask: %s isn't a valid regular expression (%s)" % (pattern, error))
    _check_skills(data.get("skills"), name)
    limits = data.get("limits")
    if limits is not None:
        if not isinstance(limits, dict) or set(limits) - set(DEFAULTS["limits"]):
            fail("limits can hold same_failure:, tool_calls: and tokens:")
        for key, value in limits.items():
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or (key == "same_failure" and value == 1):
                fail("limits.%s must be a whole number%s. 0 turns it off" % (key, " from 2" if key == "same_failure" else ""))
    rounds = data.get("rounds")
    if rounds is not None:
        if not isinstance(rounds, dict) or set(rounds) - {"keep", "parallel"}:
            fail("rounds can only have keep and parallel")
        keep, parallel = rounds.get("keep", 0), rounds.get("parallel", 1)
        if isinstance(keep, bool) or not isinstance(keep, int) or keep < 0:
            fail("rounds.keep must be a whole number: how many of each person's test rounds to keep. 0 keeps them all")
        if isinstance(parallel, bool) or not isinstance(parallel, int) or not 1 <= parallel <= 32:
            fail("rounds.parallel must be a whole number from 1 to 32: how many test commands a round runs at once")
    gate = data.get("gate")
    if gate is None:
        return
    if not isinstance(gate, dict):
        fail("gate must hold mode: and max_blocks_per_request:")
    if "mode" in gate and gate["mode"] not in MODES:
        fail("gate.mode must be block or warn, not %s" % gate["mode"])
    most = gate.get("max_blocks_per_request", 1)
    if isinstance(most, bool) or not isinstance(most, int) or not 1 <= most <= MOST_BLOCKS:
        fail("gate.max_blocks_per_request must be a whole number from 1 to %d" % MOST_BLOCKS)


# --- Reading the YAML ------------------------------------------------------

def parse(text):
    """Return the data in a small, plain part of YAML. Raises ConfigError."""
    lines = []
    for number, raw in enumerate(text.splitlines(), 1):
        content = _strip_comment(raw, number).rstrip()
        if not content.strip() or content.strip() in ("---", "..."):
            continue
        if "\t" in raw[:len(raw) - len(raw.lstrip())]:
            raise ConfigError(number, "uses a tab to indent. Use two spaces")
        indent = len(content) - len(content.lstrip(" "))
        if indent % 2:
            raise ConfigError(number, "is indented by %d spaces. Indent by two spaces for each level" % indent)
        lines.append((number, indent, content.strip()))
    if not lines:
        return None
    if lines[0][1]:
        raise ConfigError(lines[0][0], "is indented, but it's the first setting")
    value, end = _block(lines, 0, 0)
    if end < len(lines):
        raise ConfigError(lines[end][0], "is indented differently from the lines before it")
    return value


def _block(lines, i, indent):
    if lines[i][2] == "-" or lines[i][2].startswith("- "):
        return _list(lines, i, indent)
    return _map(lines, i, indent, {})


def _map(lines, i, indent, found):
    while i < len(lines) and lines[i][1] == indent:
        number, _, content = lines[i]
        if content.startswith("- ") or content == "-":
            raise ConfigError(number, "is a list item where a setting was expected")
        key, value = _key(content, number)
        if key in found:
            raise ConfigError(number, "repeats %s, which is already set above" % key)
        i += 1
        if value is None:
            nested = i < len(lines) and (lines[i][1] > indent or (lines[i][1] == indent and lines[i][2].startswith("- ")))
            if not nested:
                found[key] = None
                continue
            if lines[i][1] > indent + 2:
                raise ConfigError(lines[i][0], "is indented too far. Indent by two spaces for each level")
            found[key], i = _block(lines, i, lines[i][1])
        else:
            found[key] = _scalar(value, number)
            if i < len(lines) and lines[i][1] > indent:
                raise ConfigError(lines[i][0], "is indented, but %s already has a value" % key)
    if i < len(lines) and lines[i][1] > indent:
        raise ConfigError(lines[i][0], "is indented too far")
    return found, i


def _list(lines, i, indent):
    items = []
    while i < len(lines) and lines[i][1] == indent and (lines[i][2] == "-" or lines[i][2].startswith("- ")):
        number, _, content = lines[i]
        rest = content[1:].strip()
        i += 1
        if not rest:
            if i < len(lines) and lines[i][1] > indent:
                value, i = _block(lines, i, lines[i][1])
                items.append(value)
            else:
                items.append(None)
        elif KEY.match(rest) and not rest.startswith(("'", '"', "[")):
            key, value = _key(rest, number)
            item = {key: _scalar(value, number) if value is not None else None}
            if value is None and i < len(lines) and lines[i][1] > indent + 2:
                item[key], i = _block(lines, i, lines[i][1])
            if i < len(lines) and lines[i][1] == indent + 2:
                item, i = _map(lines, i, indent + 2, item)
            items.append(item)
        else:
            items.append(_scalar(rest, number))
    return items, i


def _key(content, number):
    match = KEY.match(content)
    if not match:
        if content.startswith("{"):
            raise ConfigError(number, "uses { }, which Exhibit can't read. Put each setting on its own line")
        raise ConfigError(number, "isn't a setting. Write it as name: value")
    return match.group(1), match.group(2)


def _scalar(text, number):
    text = text.strip()
    if text.startswith(("'", '"')):
        return _quoted(text, number)
    if text.startswith("["):
        if not text.endswith("]"):
            raise ConfigError(number, "starts a list with [ but doesn't end it with ] on the same line")
        inner = text[1:-1].strip()
        return [_scalar(part, number) for part in _split_list(inner, number)] if inner else []
    if text.startswith(("{", "&", "*", "!", "|", ">", "%", "@", "`")):
        raise ConfigError(number, "uses %s, which Exhibit can't read. Write the value plainly, or in quotes" % text[0])
    if re.search(r":\s", text):
        raise ConfigError(number, "has a second colon. Put the value in quotes")
    lower = text.lower()
    if lower in ("true", "false"):
        return lower == "true"
    if lower in ("null", "~"):
        return None
    if NUMBER.match(text):
        return float(text) if "." in text else int(text)
    return text


def _quoted(text, number):
    quote = text[0]
    end = text.find(quote, 1)
    while quote == "'" and end != -1 and text[end + 1:end + 2] == "'":
        end = text.find(quote, end + 2)
    while quote == '"' and end != -1 and text[end - 1] == "\\":
        end = text.find(quote, end + 1)
    if end == -1:
        raise ConfigError(number, "has a quote that isn't closed")
    if text[end + 1:].strip():
        raise ConfigError(number, "has more after the closing quote")
    inner = text[1:end]
    if quote == "'":
        return inner.replace("''", "'")
    return inner.replace('\\"', '"').replace("\\\\", "\\")


def _split_list(inner, number):
    parts, current, quote = [], "", None
    for char in inner:
        if quote:
            current += char
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            current += char
        elif char == ",":
            parts.append(current)
            current = ""
        elif char in "[]{}":
            raise ConfigError(number, "has a list inside a list, which Exhibit can't read")
        else:
            current += char
    if quote:
        raise ConfigError(number, "has a quote that isn't closed")
    parts.append(current)
    if any(not part.strip() for part in parts):
        raise ConfigError(number, "has an empty item in a [ ] list")
    return parts


def _strip_comment(line, number):
    """Remove a # comment, unless the # is inside quotes."""
    quote, i = None, 0
    while i < len(line):
        char = line[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1  # skip what's escaped
            elif char == quote and quote == "'" and line[i + 1:i + 2] == "'":
                i += 1  # '' is a quote inside the text
            elif char == quote:
                quote = None
        elif char in "'\"" and (i == 0 or line[i - 1] in " :-[,"):
            quote = char
        elif char == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
        i += 1
    return line
