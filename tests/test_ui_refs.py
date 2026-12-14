import http.server
import os
import re
import shlex
import shutil
import subprocess
import threading
import unittest

from tests.helpers import ROOT, temp_dir

import exhibit
from exhibit_core import diagram, projectdocs
from exhibit_core.docx import picture_size
from tests.test_browser import Site

SKILL = ROOT / "skills" / "exhibit"
SHOT = SKILL / "scripts" / "shot.mjs"
NODE = shutil.which("node")
PLAYWRIGHT = os.environ.get("EXHIBIT_PLAYWRIGHT")  # a folder where Playwright is installed


def read(name):
    return (SKILL / name).read_text(encoding="utf-8")


class GuideTest(unittest.TestCase):
    def test_ui_guide_covers_the_triggers_and_the_method(self):
        guide = read("references/ui-checks.md")
        for part in ("*.tsx", "*.jsx", "*.vue", "*.svelte", "*.html", "*.css", "*.scss", "3000, 5173, 8000 and 8080",
                     "`UNVERIFIED (no browser tool)`", "--viewport mobile", "Open each picture", "demo data"):
            self.assertIn(part, guide)

    def test_skill_links_to_both_guides(self):
        for name in ("ui-checks", "project-documents"):
            self.assertIn("(references/%s.md)" % name, read("SKILL.md"))

    def test_every_command_in_the_guides_exists(self):
        parser = exhibit.build_parser()
        text = read("references/ui-checks.md") + read("references/project-documents.md")
        found = set(re.findall(r"exhibit\.py ((?:docs|shot) [^`\n]+)", text))
        found = {c for c in found if c.startswith("docs") or "http" in c}
        self.assertGreaterEqual(len(found), 5)
        for command in found:
            with self.subTest(command=command):
                parser.parse_args(shlex.split(command))

    def test_example_diagram_can_be_drawn(self):
        example = re.search(r"```mermaid\n(.*?)```", read("references/project-documents.md"), re.S).group(1)
        self.assertEqual(len(diagram.parse(example).nodes), 4)


class TemplateTest(unittest.TestCase):
    def test_every_section_says_what_to_write(self):
        for name in projectdocs.DOCUMENTS:
            sections = read("templates/%s.md" % name).split("\n## ")[1:]
            self.assertGreaterEqual(len(sections), 6)
            for section in sections:
                self.assertRegex(section, projectdocs.PLACEHOLDER, section.splitlines()[0])


class ShotScriptTest(unittest.TestCase):
    def run_node(self, *args, cwd=None):
        return subprocess.run([NODE, str(SHOT)] + list(args), cwd=str(cwd or temp_dir(self)), encoding="utf-8",
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_is_short(self):
        self.assertLessEqual(len(SHOT.read_text(encoding="utf-8").splitlines()), 60)

    @unittest.skipUnless(NODE, "Node isn't installed")
    def test_usage_and_missing_playwright(self):
        done = self.run_node("--help")
        self.assertEqual(done.returncode, 0)
        for option in ("--url", "--out", "--click", "--wait", "--viewport"):
            self.assertIn(option, done.stdout)
        self.assertEqual(self.run_node("--url", "http://localhost").returncode, 2)
        done = self.run_node("--url", "http://localhost", "--out", "a.png")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Playwright isn't installed", done.stderr)

    @unittest.skipUnless(NODE and PLAYWRIGHT, "EXHIBIT_PLAYWRIGHT isn't set")
    def test_takes_a_screenshot_with_playwright(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        site = "http://127.0.0.1:%d" % server.server_port
        for number, (options, size) in enumerate((
            (["--click", "#export", "--wait", "#done"], (1280, 800)),
            (["--viewport", "mobile"], (780, 1688)),
        )):
            out = temp_dir(self) / ("%d.png" % number)
            done = self.run_node("--url", site + "/orders", "--out", str(out), *options, cwd=PLAYWRIGHT)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(picture_size(out.read_bytes()), size)
        out = temp_dir(self) / "missing.png"
        done = self.run_node("--url", site + "/missing", "--out", str(out), cwd=PLAYWRIGHT)
        self.assertEqual(done.returncode, 1)
        self.assertIn("HTTP 404", done.stderr)
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
