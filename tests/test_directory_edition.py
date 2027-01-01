"""The directory edition: Markdown and JSON only, with no scripts and no hooks, and nothing that changes the user's
machine beyond the task's own files: no gates to build, no settings or Git hooks to write, no other plugin to install.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITION = ROOT / "directory-edition"

IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}
TEXT = {".md", ".txt", ".json", ".yaml", ".yml"}
FONTS = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
IMAGE_NAME = re.compile(r"[\w<>*-]*\.(?:png|jpe?g|gif|webp|svg|ico|bmp|woff2?|ttf|otf|eot)\b", re.I)
MANIFEST_FIELDS = {"name", "version", "description", "author", "homepage", "repository", "license", "keywords", "icon",
                   "privacyPolicyUrl", "documentationUrl", "termsOfServiceUrl", "categories", "tags", "contributors"}
FORBIDDEN_NAMES = {"agents.md", "claude.md", "claude.local.md", "hooks.json", ".mcp.json", ".lsp.json", "monitors.json",
                   "package.json", "package-lock.json", "requirements.txt", "settings.json", "settings.local.json",
                   "pnpm-workspace.yaml", "compose.yaml", "taskfile.yml", "cmakelists.txt"}
FORBIDDEN_FOLDERS = {"hooks", "bin", "scripts", "node_modules", ".claude", "egress"}
# Text the edition must not hold: package launchers, installs, downloads, shell lines.
REFUSED_TEXT = [
    (re.compile(r"\b(?:npx|uvx|pipx|bunx)\b"), "a package launcher"),
    (re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:i|install|ci|add)\b"), "a package install"),
    (re.compile(r"\bpip3?\s+install\b|\buv\s+(?:run|pip)\b|\b(?:brew|apt|apt-get|cargo|go)\s+install\b"), "a package install"),
    (re.compile(r"\b(?:curl|wget)\s"), "a download"),
    (re.compile(r"exhibit\.py|CLAUDE_PLUGIN_ROOT"), "a script of the plugin"),
    (re.compile(r"!`"), "a shell line"),
    (re.compile(r"os\.environ|process\.env|\$\{?[A-Z_]*(?:KEY|TOKEN|SECRET|PASSWORD)\b"), "reading a secret"),
]
LASTING = re.compile(r"build-gates|gate program|\.exhibit/gates|/exhibit:accept|settings(?:\.local)?\.json|git-path hooks"
                     r"|pre-commit|pre-push|hook entr|\binstall (?:the|another) [^.\n]*plugin", re.I)
# The directory's automated review refuses text that reads as a command or names its files, matching words, so the
# edition says "the project's own test command" instead of showing one.
COMMAND_TEXT = re.compile(
    r"settings|credential|\bhooks?\b|\bagents\b|agents\.md|claude\.md|subagent|\btokens?\b|password|\bsecrets?\b"
    r"|\$[A-Za-z_{(]|\b(?:npm|pnpm|yarn|pip3?|npx|uvx|pipx|bunx|brew|apt|cargo)\b|install|download|\b(?:curl|wget)\b"
    r"|\.mcp\.json|sessionstart|allowedtools|(?<![\w-])--?[a-z][\w-]*|\bshell\b|~/\.|\.env\b|\bmcp\b", re.I)
INTERPRETER = re.compile(r"\b(?:python[\d.]*|py|node|bash|sh|pwsh|powershell|ruby|perl)(?:\s+-\S+)*\s+([\w./-]+\.(?:py|js|mjs|cjs|sh|ps1|rb|pl))\b")


def files():
    return sorted(p for p in EDITION.rglob("*") if p.is_file())


class PortalRulesTest(unittest.TestCase):
    def test_only_markdown_text_json_yaml_and_images(self):
        for path in files():
            if path.name == "LICENSE":
                continue
            self.assertIn(path.suffix.lower(), TEXT | IMAGES, path)

    def test_text_is_utf8_with_no_nul_and_nothing_starts_with_a_shebang(self):
        for path in files():
            data = path.read_bytes()
            self.assertFalse(data.startswith(b"#!"), path)
            if path.suffix.lower() not in IMAGES:
                self.assertNotIn(b"\0", data, path)
                data.decode("utf-8")

    def test_files_other_than_images_are_500_kib_together(self):
        size = sum(p.stat().st_size for p in files() if p.suffix.lower() not in IMAGES)
        self.assertLessEqual(size, 500 * 1024)

    def test_no_name_or_folder_the_directory_refuses(self):
        for path in files():
            relative = path.relative_to(EDITION)
            self.assertNotIn(path.name.lower(), FORBIDDEN_NAMES, relative)
            self.assertFalse(path.name.lower().endswith("-lock.json"), relative)
            self.assertFalse(FORBIDDEN_FOLDERS & {part.lower() for part in relative.parts[:-1]}, relative)

    def test_the_manifest_has_only_allowed_fields_and_its_folder_only_the_manifest_and_icon(self):
        manifest = json.loads((EDITION / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(manifest), MANIFEST_FIELDS)
        self.assertEqual(manifest["icon"], "./.claude-plugin/icon.png")
        self.assertEqual(sorted(p.name for p in (EDITION / ".claude-plugin").iterdir()), ["icon.png", "plugin.json"])

    def test_no_json_holds_settings(self):
        for path in files():
            if path.suffix.lower() == ".json":
                text = path.read_text(encoding="utf-8")
                for key in ("hooks", "env", "permissions", "command", "mcpServers"):
                    self.assertNotIn('"%s"' % key, text, path)

    def test_the_icon_is_a_png_without_an_archive_inside(self):
        data = (EDITION / ".claude-plugin" / "icon.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertNotIn(b"PK\x03\x04", data)

    def test_no_text_the_directory_refuses(self):
        names = {p.name for p in files()}
        for path in files():
            if path.suffix.lower() in IMAGES:
                continue
            text = path.read_text(encoding="utf-8")
            for pattern, what in REFUSED_TEXT:
                found = pattern.search(text)
                self.assertIsNone(found, "%s has %s: %s" % (path.relative_to(EDITION), what, found and found.group(0)))
            for named in INTERPRETER.findall(text):
                self.assertNotIn(Path(named).name, names, "%s runs one of the plugin's files" % path.relative_to(EDITION))

    def test_no_file_mention_outside_code(self):
        """Claude Code reads @path in a command or skill as a file to include."""
        for path in files():
            if path.suffix.lower() == ".md":
                text = re.sub(r"(```|~~~).*?\1", " ", path.read_text(encoding="utf-8"), flags=re.S)
                text = re.sub(r"`[^`\n]*`", " ", text)
                self.assertIsNone(re.search(r"(?:^|\s)@[\w./]", text), path.relative_to(EDITION))

    def test_every_link_between_its_files_works(self):
        for path in files():
            if path.suffix.lower() == ".md":
                for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8")):
                    if not re.match(r"\w+://", target):
                        self.assertTrue((path.parent / target).exists(), "%s links to %s" % (path.relative_to(EDITION), target))

    def test_its_version_is_the_plugins(self):
        mine = json.loads((EDITION / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        main = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(mine, main)


    def test_only_the_icon_and_no_text_names_an_image(self):
        """In a new plugin the directory takes the icon alone, and counts it as another image if any text names one."""
        self.assertEqual([p.relative_to(EDITION).as_posix() for p in files() if p.suffix.lower() in IMAGES | FONTS],
                         [".claude-plugin/icon.png"])
        for path in files():
            if path.suffix.lower() in TEXT and path.name != "plugin.json":
                found = IMAGE_NAME.search(path.read_text(encoding="utf-8"))
                self.assertIsNone(found, "%s names %s" % (path.relative_to(EDITION), found and found.group(0)))

    def test_no_command_or_file_name_the_review_refuses(self):
        for path in files():
            if path.suffix.lower() in TEXT and path.name != "LICENSE":
                for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    found = COMMAND_TEXT.search(line)
                    self.assertIsNone(found, "%s:%d has %r" % (path.relative_to(EDITION), number, found and found.group(0)))

    def test_nothing_makes_a_lasting_change_to_the_machine(self):
        """The directory refuses, without a person's review, a plugin that builds hooks or changes settings."""
        for path in files():
            if path.suffix.lower() == ".md":
                text = path.read_text(encoding="utf-8")
                found = LASTING.search(text)
                self.assertIsNone(found, "%s has %s" % (path.relative_to(EDITION), found and found.group(0)))
        self.assertEqual(sorted(p.name for p in (EDITION / "skills").iterdir()), ["exhibit"])
        self.assertFalse((EDITION / "commands" / "accept.md").exists())


class SameMethodTest(unittest.TestCase):
    """The edition keeps what the main plugin's check runner does, as guidance."""

    def test_a_missing_program_or_an_old_failure_is_never_a_result(self):
        text = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("If the output says a program the check runs wasn't found, the row is `FAIL`", text)
        self.assertIn("whatever the exit code", text)
        self.assertIn("A failed check runs again after the fix. Never give its old result.", text)
        self.assertIn("If git tracks compiled files", text)

    def test_each_check_is_written_for_the_tool_that_runs_it(self):
        text = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("Write each check in the form your command tool accepts, and try it once before the edit.", text)
        self.assertIn("On Windows, a program path written with `/` may not start.", text)

    def test_the_criteria_come_before_the_first_edit(self):
        """The plugin has a hook that says so before the first edit. The edition has none, so its text says it."""
        skill = (EDITION / "skills" / "exhibit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("**Before your first edit** (reading code first is fine)", skill)
        for folder in (EDITION, ROOT):
            text = (folder / "skills" / "exhibit" / "references" / "red-flags.md").read_text(encoding="utf-8")
            self.assertIn("| \"I'll make this first edit, then start\" | That edit is where the criteria get skipped.", text)

    def test_a_passed_check_is_given_again_only_while_nothing_it_reads_changed(self):
        text = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("A check that passed may be given again instead of run only when it says which files it reads", text)
        self.assertIn("you changed none of those files and ran nothing that changes files", text)
        self.assertIn("Name every file it reads, tests and config included, or leave it out.", text)
        guide = (EDITION / "skills" / "exhibit" / "references" / "config.md").read_text(encoding="utf-8")
        self.assertIn("| `reuse` |", guide)

    def test_the_team_can_turn_the_documents_off(self):
        skill = (EDITION / "skills" / "exhibit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("update it, unless `exhibit.yml` has `documents: false`.", skill)
        guide = (EDITION / "skills" / "exhibit" / "references" / "config.md").read_text(encoding="utf-8")
        self.assertIn("| `documents` | `false` turns the project documents off: create and update nothing in `docs/`.", guide)

    def test_a_documents_wording_has_a_test(self):
        text = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("A criterion about a document's wording can have a `test:` too: a search of that file for the exact "
                      "text, which fails when the text is missing.", text)

    def test_checks_write_to_no_file_and_sign_in_values_are_masked(self):
        skill = (EDITION / "skills" / "exhibit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("never change or delete data or files to verify, and never send a check's output into a project file.", skill)
        self.assertIn("where output has a sign-in value in it, write `[masked]` in its place first.", skill)

    def test_a_signed_in_page_uses_the_projects_own_script(self):
        rule = ("f the project has its own screenshot script that signs in with a test account, use it as the check, "
                "such as `check: <the project's screenshot script>`, then open the picture as for any screenshot. "
                "Otherwise the row is `UNVERIFIED (needs sign-in)`. Never sign in with the user's own account or type "
                "sign-in values into a command.")
        for folder in (EDITION, ROOT):
            text = (folder / "skills" / "exhibit" / "references" / "ui-checks.md").read_text(encoding="utf-8")
            self.assertIn(rule, " ".join(text.split()), folder)

    def test_its_readme_tells_people_what_changed(self):
        """The edition's README says what its skill now does: criteria first, checks given again, documents off."""
        text = (EDITION / "README.md").read_text(encoding="utf-8")
        self.assertIn("sets checkable criteria before its first edit", text)
        self.assertIn("Its row then says `Given again: nothing it reads changed`", text)
        self.assertIn("With `documents: false` in `exhibit.yml`, it leaves `docs/` alone.", text)
        evidence = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("`Given again: nothing it reads changed`", evidence, "the README quotes the skill's own words")

    def test_a_passing_check_is_quoted_by_its_summary(self):
        text = (EDITION / "skills" / "exhibit" / "references" / "evidence-format.md").read_text(encoding="utf-8")
        self.assertIn("When a check passed, read the end of its log for the summary", text)
        self.assertIn("When it failed, read every failure.", text)


if __name__ == "__main__":
    unittest.main()
