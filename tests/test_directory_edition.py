"""The directory edition: Markdown and JSON only, with no scripts and no hooks.

Its build-gates specs describe the full plugin's gates exactly, so the cases and patterns they quote are checked against
the plugin's own code here: a change to one without the other fails.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITION = ROOT / "directory-edition"
SPECS = EDITION / "skills" / "build-gates" / "specs"
sys.path.insert(0, str(ROOT / "scripts"))

from exhibit_core import claims, evidence, fingerprint, gate, ledger, limits, masking, safety, unchanged  # noqa: E402

IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}
TEXT = {".md", ".txt", ".json", ".yaml", ".yml"}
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
INTERPRETER = re.compile(r"\b(?:python[\d.]*|py|node|bash|sh|pwsh|powershell|ruby|perl)(?:\s+-\S+)*\s+([\w./-]+\.(?:py|js|mjs|cjs|sh|ps1|rb|pl))\b")


def files():
    return sorted(p for p in EDITION.rglob("*") if p.is_file())


def spec(name):
    return (SPECS / name).read_text(encoding="utf-8")


def table(text, heading):
    """The rows of the first table under a ### heading, as lists of cells."""
    part = text.split("### %s\n" % heading, 1)[1].split("\n#", 1)[0]
    rows = []
    for line in part.splitlines():
        if line.startswith("|") and not re.match(r"\|[-| :]+\|$", line):
            rows.append([cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip()[1:-1])])
    return rows[1:]  # without the header


def code(cell):
    return cell[1:-1] if cell.startswith("`") and cell.endswith("`") else cell


def yes(cell):
    return {"yes": True, "no": False}[cell]


def squeeze(text):
    return re.sub(r"\s+", "", text)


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


class SpecsTest(unittest.TestCase):
    NAMES = ("ledger.md", "stop-gate.md", "limits.md", "accept.md", "fingerprint.md", "evidence-check.md", "check-runner.md",
             "commit-hooks.md")

    def test_every_gate_has_a_spec_with_conformance_cases(self):
        skill = (EDITION / "skills" / "build-gates" / "SKILL.md").read_text(encoding="utf-8")
        for name in self.NAMES:
            with self.subTest(spec=name):
                text = spec(name)
                self.assertIn("\n## Conformance\n", text)
                self.assertGreaterEqual(len(re.findall(r"(?m)^\| .+ \|$", text.split("\n## Conformance\n")[1])), 6)
                self.assertIn("(specs/%s)" % name, skill)

    def test_claim_cases(self):
        rows = table(spec("stop-gate.md"), "Claim cases")
        self.assertGreaterEqual(len(rows), 50)
        for message, expected in rows:
            text = message.replace("\\n", "\n").replace("\\*", "*")
            with self.subTest(message=text):
                self.assertEqual(claims.is_claim(text), yes(expected))

    def test_change_cases(self):
        for command, expected in table(spec("ledger.md"), "Change cases"):
            with self.subTest(command=command):
                self.assertEqual(ledger.changes_files(code(command)), yes(expected))

    def test_refusal_cases(self):
        for command, expected in table(spec("check-runner.md"), "Refusal cases"):
            with self.subTest(command=command):
                self.assertEqual(safety.reason(code(command)) is not None, yes(expected))

    def test_masking_cases(self):
        for text, expected in table(spec("check-runner.md"), "Masking cases"):
            with self.subTest(text=text):
                self.assertEqual(masking.mask(code(text)), code(expected))

    def test_verdict_cases(self):
        for results, expected in table(spec("evidence-check.md"), "Verdict cases"):
            rows = [evidence.Row(n, "c", "", result.strip(), None, "", []) for n, result in enumerate(results.split(","), 1)]
            with self.subTest(results=results):
                self.assertEqual(evidence.expected_verdict(rows), expected)

    def test_match_cases(self):
        for recorded, current, expected in table(spec("fingerprint.md"), "Match cases"):
            with self.subTest(recorded=recorded, current=current):
                self.assertEqual(fingerprint.matches(recorded, current) and current != fingerprint.UNAVAILABLE, yes(expected))

    def test_the_patterns_quoted_are_the_plugins(self):
        quoted = {name: squeeze(spec(name).replace('\\"', '"')) for name in self.NAMES}

        def check(name, pattern):
            with self.subTest(spec=name, pattern=pattern[:60]):
                self.assertIn(squeeze(pattern.replace('\\"', '"')), quoted[name])

        for pattern in (gate.ROUTINE, gate.PYTHON):
            check("stop-gate.md", pattern.pattern)
        for pattern in (claims.VERDICT, claims.CLAIM, claims.DOUBT, claims.WAITING, claims.OFFER, claims.CODE):
            check("stop-gate.md", pattern.pattern)
        for pattern in (ledger.CHANGES, ledger.REDIRECT, ledger.HEREDOC, ledger.QUOTED):
            check("ledger.md", pattern.pattern)
        for pattern in (evidence.PROOF_PATH, evidence.URL):
            check("evidence-check.md", pattern.pattern)
        for pattern in (unchanged.DATABASE, safety.SEARCHES, safety.RUNS_CODE, safety.ARGUMENT, safety.SQL_FILE):
            check("check-runner.md", pattern.pattern)
        check("check-runner.md", safety.START)
        check("check-runner.md", safety.GIT)
        check("check-runner.md", "NET: " + safety.NET)
        net = "|".join(safety.NET.split(", "))
        words = "|".join(limits.WAIT_WORDS.split(", "))
        check("limits.md", "WORDS: " + limits.WAIT_WORDS)
        check("limits.md", limits.WAITS.pattern.replace(words, "WORDS"))
        for pattern, why in safety.COMMANDS:
            text = pattern.replace(safety.START, "START").replace(safety.GIT, "GIT").replace(net, "NET")
            check("check-runner.md", "%s  => %s" % (text, why))
        for pattern, why in safety.SQL_WRITES:
            check("check-runner.md", "%s  => %s" % (pattern, why))
        for pattern, kind in masking.SECRETS:
            check("check-runner.md", pattern.pattern)
            check("check-runner.md", kind)
        for pattern in masking.PLACES:
            check("check-runner.md", pattern.pattern)

    def test_the_lists_quoted_are_the_plugins(self):
        tools = re.search(r"TOOLS: (.+)", spec("stop-gate.md")).group(1).split()
        self.assertEqual(tools, sorted(gate.TOOLS - {"npx"}), "the spec leaves out package launchers, nothing else")
        ignored = spec("fingerprint.md").split("## What doesn't count")[1].split("```text\n")[1].split("```")[0].split()
        self.assertEqual(tuple(ignored), fingerprint.IGNORED)
        self.assertIn("**2 seconds**", spec("overview.md"))
        self.assertEqual(gate.SAME_TIME, 2)


if __name__ == "__main__":
    unittest.main()
