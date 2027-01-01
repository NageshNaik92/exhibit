"""Set up a project for Exhibit: settings, the evidence folder's .gitignore and the documents.

Safe to run again: it only adds what's missing, and never changes what's there.
"""
from pathlib import Path

from . import config, projectdocs, testdocs
from .paths import evidence_dir

PLUGIN = Path(__file__).resolve().parents[2]
EXAMPLE = PLUGIN / "exhibit.example.yml"
EVIDENCE_GITIGNORE = PLUGIN / "skills" / "exhibit" / "templates" / "evidence.gitignore"
# These lines keep the task folders private. Sharing them means leaving them out.
PRIVATE = ("# To share the task folders as well, delete the next two lines.", "/*", "!/.gitignore")
SHARE_LINE = "commit_evidence: false"
# The example's rules are about its own tables, so a new project gets them as comments.
EXAMPLES_ONLY = ("keys:", "reconcile:", "never_done_if:")


def init(root, share_evidence=False, docs=True):
    """Return what was done, one line each."""
    root = Path(root)
    done = [_settings(root, share_evidence)]
    settings, problem = config.settings(root)
    if problem:
        done.append("Problem: %s. The evidence folder's .gitignore uses the defaults until it's fixed." % problem)
    done.append(_evidence_gitignore(root, settings))
    done.append(_root_gitignore(root, settings))
    if docs and not config.documents_on(root):
        done.append("The project documents are off in exhibit.yml (documents: false), so none were created.")
    elif docs:
        created = testdocs.init(root) + projectdocs.init(root)
        testdocs.build(root)
        projectdocs.build(root)
        done.append("Created in docs/: %s." % ", ".join(created) if created else "The project documents were already set up.")
    return done


def _settings(root, share_evidence):
    try:
        existing = config.find(root)
    except config.ConfigError as error:
        return "Left the settings as they are: %s" % error
    if existing is not None:
        return "%s is already there, so it was left as it is." % existing.name
    text = starter(EXAMPLE.read_text(encoding="utf-8"))
    if share_evidence:
        text = text.replace(SHARE_LINE, "commit_evidence: true", 1)
    (root / "exhibit.yml").write_text(text, encoding="utf-8")
    return ("Created exhibit.yml. Every setting in it is the default, and the table rules are examples in comments "
            "until you fill them in.")


def starter(example):
    """The example, with the rules about its own tables turned into comments."""
    lines, inside = [], None
    for line in example.splitlines():
        indent = len(line) - len(line.lstrip())
        if inside is not None and line.strip() and indent <= inside:
            inside = None
        if inside is not None and line.strip():
            line = " " * indent + "# " + line.strip()
        elif line.strip() in EXAMPLES_ONLY:
            inside = indent
            line += "  # for example:"
        lines.append(line)
    return "\n".join(lines) + "\n"


def _evidence_gitignore(root, settings):
    folder = evidence_dir(root, settings)
    target = folder / ".gitignore"
    name = target.relative_to(root).as_posix()
    share = settings["commit_evidence"]
    if target.is_file():
        private = "/*" in target.read_text(encoding="utf-8").splitlines()
        if private and share:
            return ("%s keeps the task folders private, but exhibit.yml says to share them. It was left as it is: delete "
                    "its /* and !/.gitignore lines to share them." % name)
        return "%s is already there, so it was left as it is." % name
    lines = EVIDENCE_GITIGNORE.read_text(encoding="utf-8").splitlines()
    if share:
        lines = [line for line in lines if line not in PRIVATE]
    folder.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "Created %s: %s." % (name, "task folders are shared, raw logs aren't" if share else "everything in it stays private")


def _root_gitignore(root, settings):
    """The ledger holds the text of every command, so keep it out of Git even if the folder's own .gitignore changes."""
    line = evidence_dir(root, settings).relative_to(root).as_posix() + "/.ledger/"

    target = root / ".gitignore"
    text = target.read_text(encoding="utf-8") if target.is_file() else ""
    there = {entry.strip() for entry in text.splitlines()}
    wanted = [(comment, entry) for comment, entry in (
        ("# Exhibit's ledger of commands, which stays on this computer", line),
        ("# Your own choice of skills for Exhibit", config.LOCAL)) if entry not in there]
    if not wanted:
        return ".gitignore already leaves out %s and %s." % (line, config.LOCAL)
    if text and not text.endswith("\n"):
        text += "\n"
    if text.strip():
        text += "\n"
    text += "".join("%s\n%s\n" % pair for pair in wanted)
    target.write_text(text, encoding="utf-8")
    return "Added %s to .gitignore." % " and ".join(entry for _, entry in wanted)
