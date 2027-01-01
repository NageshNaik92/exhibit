"""The architecture and deployment documents.

Each one is a Markdown file, with its pictures in images/ next to it. The Word
file is built from them.
"""
import hashlib
import os
import re
from pathlib import Path
from urllib.parse import unquote

from . import diagram, docx, safety
from .markdown import parse, plain_text
from .shell import execute, is_missing, tidy
from .testdocs import DocsError, replace, write_text

DOCUMENTS = {"Architecture": "docs/architecture", "Deployment": "docs/deployment"}
TEMPLATES = Path(__file__).resolve().parents[2] / "skills" / "exhibit" / "templates"
PLACEHOLDER = re.compile(r"<!--\s*TODO\b:?\s*(.*?)\s*-->", re.S)
CAPTURED = re.compile(r"^console\s+captured(?:\s+([0-9a-f]{12}))?$")
MAX_LINES = 60


def source(root, name):
    return Path(root) / DOCUMENTS[name] / (name + ".md")


def existing(root):
    return [name for name in DOCUMENTS if source(root, name).is_file()]


def init(root):
    """Create the documents that are missing from the templates. Return their names."""
    created = []
    for name in DOCUMENTS:
        path, template = source(root, name), TEMPLATES / (name + ".md")
        if not path.is_file() and template.is_file():
            write_text(path, template.read_text(encoding="utf-8"))
            created.append(path.name)
    return created


def _read(path):
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise DocsError("%s isn't saved as UTF-8." % path.name)


# --- Building -------------------------------------------------------------

def build(root, overwrite=False):
    """Rebuild the Word files that are out of date. Return their names."""
    waiting = []
    for name in existing(root):
        broken = _cannot_build(root, name)
        if broken:
            raise DocsError("%s.docx can't be built:\n%s" % (name, "\n".join("- " + p for p in broken)))
        path, parts = source(root, name).with_suffix(".docx"), _parts(root, name)
        state = _state(path, parts)
        if state == "edited" and not overwrite:
            raise DocsError(
                "%s was changed by hand, so it wasn't replaced. Put those changes in %s, then run: "
                "exhibit.py docs build --overwrite" % (path.name, source(root, name).name))
        if state != "current":
            waiting.append((path, parts))
    for path, parts in waiting:
        replace(path, docx.pack(parts))
    return [path.name for path, _ in waiting]


def _state(path, parts):
    if not path.is_file():
        return "missing"
    try:
        found = docx.read_parts(path.read_bytes())
    except PermissionError:
        raise DocsError("%s can't be opened. If it's open in another program, close it and try again." % path.name)
    if found == parts:
        return "current"
    return "old" if docx.is_untouched(found) else "edited"


def _parts(root, name):
    folder, blocks = source(root, name).parent, parse(_read(source(root, name)))
    pictures = {b.info: (folder / unquote(b.info)).read_bytes() for b in blocks if b.kind == "picture"}
    return docx.build(blocks, pictures)


# --- Checks ---------------------------------------------------------------

def check(root):
    """Return (problems, notes) for both documents."""
    problems, notes = [], []
    for name, folder in DOCUMENTS.items():
        path = source(root, name)
        if not path.is_file():
            problems.append("%s/%s.md doesn't exist. Run: exhibit.py docs init" % (folder, name))
            continue
        broken = _cannot_build(root, name)
        problems += broken + _unfinished(root, name)
        lines = _placeholders(root, name)
        if lines:
            notes.append("%s.md has %d section%s from the template still to write (line %s). Write the ones your work "
                         "changes; /exhibit:init can write the rest." % (name, len(lines), "" if len(lines) == 1 else "s",
                                                                          ", ".join(str(n) for n in lines)))
        if not broken:
            state = _state(path.with_suffix(".docx"), _parts(root, name))
            if state == "edited":
                problems.append("%s.docx was changed by hand. Put those changes in %s.md, then run: exhibit.py docs build --overwrite" % (name, name))
            elif state != "current":  # built, not kept in Git, so it's only a note
                notes.append("%s.docx %s. To read it in Word, run: exhibit.py docs build" % (
                    name, "isn't built here" if state == "missing" else "is out of date"))
        used = {_key(path.parent / unquote(b.info)) for b in parse(_read(path)) if b.kind == "picture"}
        spare = [p.name for p in sorted((path.parent / "images").glob("*")) if p.is_file() and _key(p) not in used]
        if spare:
            notes.append("%s.md doesn't use these pictures: %s." % (name, ", ".join(spare)))
    return problems, notes


def _key(path):
    """Return a path that can be compared. Path.resolve() fails on a web address on Windows with Python 3.8."""
    return os.path.normcase(os.path.abspath(str(path)))


def _cannot_build(root, name):
    """Return what stops the Word file from being built."""
    path, found = source(root, name), []
    text = _read(path)
    for block in parse(text):
        where = "%s, line %d" % (path.name, block.line)
        if block.kind == "picture":
            picture = path.parent / unquote(block.info)
            if "://" in block.info:
                found.append("%s: save the picture in images/ instead of linking to it." % where)
            elif not picture.is_file():
                found.append("%s: %s doesn't exist." % (where, block.info))
            elif not docx.picture_size(picture.read_bytes()):
                found.append("%s: %s isn't a PNG or JPEG picture." % (where, block.info))
            if not block.text:
                found.append("%s: the picture has no caption. Write what it shows between the square brackets." % where)
        elif block.kind == "code" and block.info.split(" ")[0] == "mermaid":
            try:
                _, scale = docx.fit(block.text)
            except diagram.DiagramError as error:
                found.append("%s: the diagram can't be drawn: %s." % (where, error))
                continue
            if scale < docx.SMALLEST:
                found.append("%s: the diagram is too big to read on a page. Shorten its labels or split it into smaller ones." % where)
        elif block.kind != "code":
            words = [span for row in block.rows for cell in row for span in cell] or block.spans
            plain = "".join(span.text for span in words if not span.code)
            if re.search(r"!$", plain.split("\n")[0]) and any(span.href.endswith((".png", ".jpg")) for span in words):
                found.append("%s: put the picture on a line of its own." % where)
            html = re.search(r"</?[a-z][a-z0-9]*(\s[^<>]*)?/?>", plain)
            if html:
                found.append("%s: %s would show as text in Word. Use Markdown, or put it in code ticks." % (where, html.group()))
    return found


def _placeholders(root, name):
    """Return the line of each section that's still as the template left it.

    They're notes, not problems: writing a whole document isn't part of every small change.
    """
    text = _read(source(root, name))
    return [text.count("\n", 0, match.start()) + 1 for match in PLACEHOLDER.finditer(text)]


def _unfinished(root, name):
    """Return what has to be captured or fixed."""
    path, found = source(root, name), []
    text = _read(path)
    blocks = parse(text)
    headings = {docx.anchor(plain_text(b.spans)) for b in blocks if b.kind == "heading"}
    for block in blocks:
        where = "%s, line %d" % (path.name, block.line)
        captured = CAPTURED.match(block.info) if block.kind == "code" else None
        if captured:
            if not captured.group(1):
                found.append("%s: the output hasn't been captured yet. Run: exhibit.py docs capture" % where)
            elif captured.group(1) != _stamp(block.text):
                found.append("%s: the output was changed by hand. Run: exhibit.py docs capture" % where)
        for span in [s for row in block.rows for cell in row for s in cell] + block.spans:
            target = span.href
            if target.startswith("#"):
                if target[1:].lower() not in headings:
                    found.append("%s: no heading matches the link %s." % (where, target))
            elif target and not re.match(r"[a-z][a-z0-9+.-]*:", target) and not (path.parent / unquote(target.split("#")[0])).exists():
                found.append("%s: the link to %s is broken." % (where, target))
    return found


# --- Command output -------------------------------------------------------

def captures(root):
    """Return (document, line, command) for every command whose output is shown."""
    return [(name, block.line, command) for name in existing(root) for block in parse(_read(source(root, name)))
            if block.kind == "code" and CAPTURED.match(block.info) for command in _commands(block.text)]


def capture(root, timeout=60, progress=lambda line: None):
    """Run the commands shown in the documents and write down what they print.

    Nothing is changed unless every command works.
    """
    updated = {}
    for name in existing(root):
        path = source(root, name)
        text = _read(path)
        lines = text.split("\n")
        for block in reversed(parse(text)):  # from the end, so that the line numbers stay right
            if block.kind != "code" or not CAPTURED.match(block.info):
                continue
            where = "%s, line %d" % (path.name, block.line)
            commands = _commands(block.text)
            if not commands:
                raise DocsError("%s: start the block with a command, such as: $ python app.py --help" % where)
            shown = "\n".join("$ %s\n%s" % (c, _output(root, c, timeout, where)) for c in commands).rstrip("\n")
            indent = re.match(r"\s*", lines[block.line - 1]).group()
            fence = re.match(r"\s*([`~]+)", lines[block.line - 1]).group(1)
            if fence in shown:
                raise DocsError("%s: the output contains %s. Open and close the block with more of them." % (where, fence))
            lines[block.line - 1] = "%s%sconsole captured %s" % (indent, fence, _stamp(shown))
            lines[block.line:block.end] = [indent + line if line else "" for line in shown.split("\n")]
            progress("%s: %s" % (where, "; ".join(commands)))
        updated[path] = "\n".join(lines)
    for path, text in updated.items():
        write_text(path, text)


def _commands(text):
    return [line[2:].strip() for line in text.split("\n") if line.startswith("$ ") and line[2:].strip()]


def _output(root, command, timeout, where):
    refused = safety.reason(command, root)
    if refused:
        raise DocsError('%s: Exhibit doesn\'t run "%s", because it %s. Show a command that only reads. Nothing was changed.'
                        % (where, command, refused))
    output, code = execute(root, command, timeout)
    if code != 0:
        if is_missing(root, command, code):
            reason = "%s isn't installed on this computer" % command.split()[0]
        elif code is None:
            reason = "it was stopped after %d seconds" % timeout
        else:
            from . import masking
            last = masking.mask(tidy(root, output), masking.team_patterns(root)).strip().splitlines()[-1:]
            reason = " ".join(["exit code %d." % code] + last)
        raise DocsError('%s: "%s" didn\'t work: %s. Nothing was changed.' % (where, command, reason))
    from . import masking
    output = masking.mask(tidy(root, output), masking.team_patterns(root))  # the documents are shared through Git
    lines = [line.rstrip() for line in output.strip("\n").split("\n")]
    # A line that starts with "$ " would be taken for a command next time.
    lines = [" " + line if line.startswith("$ ") else line for line in lines]
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES] + ["... %d more lines" % (len(lines) - MAX_LINES)]
    return "\n".join(lines)


def _stamp(text):
    text = "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

