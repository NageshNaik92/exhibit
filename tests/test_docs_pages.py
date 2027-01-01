"""The pages people read first: every link works, and each page answers what it promises."""
import re
import unittest

from tests.helpers import ROOT

PAGES = ["README.md", "CONTRIBUTING.md", "SECURITY.md", "examples/duckdb-orders/README.md",
         "examples/duckdb-orders/DEMO.md"] + sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md"))
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def _anchor(heading):
    """The id GitHub gives a heading."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def _anchors(path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return {_anchor(m.group(1)) for m in re.finditer(r"(?m)^#{1,6} (.+)$", text)}


class LinksTest(unittest.TestCase):
    def test_every_relative_link_and_anchor_exists(self):
        for page in PAGES:
            path = ROOT / page
            text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
            for target in LINK.findall(text):
                if re.match(r"[a-z]+:", target):
                    continue
                file_part, _, anchor = target.partition("#")
                linked = (path.parent / file_part).resolve() if file_part else path
                self.assertTrue(linked.exists(), "%s links to %s, which doesn't exist" % (page, target))
                if anchor and linked.suffix == ".md":
                    self.assertIn(anchor, _anchors(linked), "%s links to a missing heading: %s" % (page, target))

    def test_the_check_would_catch_a_broken_anchor(self):
        self.assertEqual(_anchor("With superpowers, or on its own"), "with-superpowers-or-on-its-own")
        self.assertNotIn("no-such-heading", _anchors(ROOT / "README.md"))


class ReadmeTest(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_follows_the_outline(self):
        for heading in ("Install", "Try it", "What you get", "Data checks", "Team settings",
                        "With superpowers, or on its own", "How it works", "The stop gate", "Privacy",
                        "If something goes wrong", "Questions", "Roadmap", "Contributing", "Licence"):
            self.assertIn("\n## %s\n" % heading, self.text)
        for words in ("actions/workflows/ci.yml/badge.svg", "assets/demo_replay.gif", "**The problem.**",
                      "Other agents get the method and the evidence table, not the stop gate", "```mermaid",
                      "```yaml", "scripts/start.py"):
            self.assertIn(words, self.text)

    def test_the_top_says_why_how_and_whats_new(self):
        top = self.text.split("\n## Install\n")[0]
        for words in ("**Why teams use it**", "**Quick start.**", "VERDICT: DONE", "**New since the last release,**",
                      "CHANGELOG.md", "documents: false", "[reads: src/**]", "docs retire"):
            self.assertIn(words, top)
        self.assertNotIn("stars", top.lower(), "no claims the project can't back")

    def test_the_hook_pages_match_the_hook_command(self):
        import json
        command = json.loads((ROOT / "hooks" / "claude-code.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        self.assertNotIn("||", command["hooks"][0]["command"], "Windows PowerShell 5.1 refuses it")
        guide = (ROOT / "docs" / "guide.md").read_text(encoding="utf-8")
        self.assertIn("Use only `;` and the plugin's own path, and end with `exit 0`", guide)
        self.assertIn("refuses `||`", guide)

    def test_lists_every_data_check(self):
        rows = self.text.split("## Data checks")[1].split("\n## ")[0].count("\n| ") - 1
        self.assertEqual(rows, 8 - 1)  # D2 and D3 share a row


class PagesTest(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding="utf-8")

    def test_faq_answers_the_usual_questions(self):
        text = self.read("docs/guide.md").split("## Questions")[1].split("\n## ")[0]
        for topic in ("credentials", "slower", "turn it off", "Windows", "VS Code", "Cursor", "superpowers"):
            self.assertIn(topic, text)

    def test_the_demo_quotes_the_refusal_the_plugin_gives(self):
        from exhibit_core import ledger
        said = ledger.FIRST_EDIT % ("models/marts/fct_orders.sql", "So this edit wasn't made. Load the exhibit skill, "
                                    "start the task and write CRITERIA.md, then make the edit again.")
        demo = " ".join(self.read("examples/duckdb-orders/DEMO.md").split())
        self.assertIn(said, demo)
        self.assertIn("panel 3 on 1 January 2027", self.read("README.md"))

    def test_security_says_what_it_promises_and_how_to_report(self):
        text = self.read("SECURITY.md")
        for words in ("No network", "No secrets", "Read-only checks", "Report a vulnerability"):
            self.assertIn(words, text)

    def test_how_it_works_has_a_diagram_and_the_steps(self):
        text = self.read("docs/guide.md").split("## How it works")[1].split("\n## Questions")[0]
        self.assertIn("```mermaid", text)
        self.assertEqual(len(re.findall(r"(?m)^[1-6]\. \*\*", text)), 6)

    def test_docs_holds_one_guide_and_the_project_documents(self):
        names = sorted(p.name for p in (ROOT / "docs").iterdir())
        self.assertEqual(names, [".gitignore", "architecture", "deployment", "guide.md", "testing"])
        guide = self.read("docs/guide.md")
        for heading in ("How it works", "Questions", "Compatibility", "Exhibit with superpowers, or on its own", "Known limits"):
            self.assertIn("\n## %s\n" % heading, guide)

    def test_every_link_to_a_file_in_the_repo_works(self):
        for path in [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "docs" / "guide.md"]:
            for target in re.findall(r"\]\(([^)#:]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8")):
                with self.subTest(page=path.name, link=target):
                    self.assertTrue((path.parent / target).exists())


if __name__ == "__main__":
    unittest.main()
