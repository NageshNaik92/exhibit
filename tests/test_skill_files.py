import re
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
REFERENCES = ("evidence-format.md", "verdicts.md", "red-flags.md")
RESULT = re.compile(r"^(PASS|FAIL|UNVERIFIED \([^()\s][^()]*\))$")


def read(relative):
    return (SKILL_DIR / relative).read_text(encoding="utf-8")


def frontmatter(text):
    _, block, _ = text.split("---\n", 2)
    return dict(line.split(": ", 1) for line in block.strip().splitlines())


def example_tables():
    """Yield (file, results, block) for each worked evidence table."""
    for name in REFERENCES:
        for block in re.findall(r"```markdown\n(.*?)```", read("references/" + name), re.S):
            if "VERDICT:" in block:
                rows = re.findall(r"^\| \d+ \|.*$", block, re.M)
                cells = [[c.strip() for c in row.strip("|").split("|")] for row in rows]
                yield name, cells, block


def expected_verdict(results):
    if "FAIL" in results:
        return "NOT DONE"
    unverified = sum(r.startswith("UNVERIFIED") for r in results)
    return "DONE WITH %d UNVERIFIED" % unverified if unverified else "DONE"


class SkillTest(unittest.TestCase):
    def test_frontmatter(self):
        meta = frontmatter(read("SKILL.md"))
        self.assertEqual(meta["name"], "exhibit")
        self.assertTrue(meta["description"].strip())
        self.assertLessEqual(len(meta["description"]), 1024)

    def test_body_is_short(self):
        self.assertLessEqual(len(read("SKILL.md").splitlines()), 200)

    def test_no_accidental_substitutions(self):
        # Claude Code expands $ARGUMENTS, $0 and !`cmd` in a skill body.
        text = read("SKILL.md").replace("${CLAUDE_PLUGIN_ROOT}", "")
        self.assertNotIn("$", text)
        self.assertNotIn("!`", text)

    def test_links_resolve(self):
        for path in SKILL_DIR.rglob("*.md"):
            for target in re.findall(r"\]\(([^)#]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in target:
                    self.assertTrue((path.parent / target).is_file(), "%s -> %s" % (path, target))


class TemplateTest(unittest.TestCase):
    def test_criteria_template(self):
        text = read("templates/CRITERIA.md")
        self.assertTrue(text.startswith("# Criteria — "))
        for field in ("Created:", "Request:", "Baselines:"):
            self.assertRegex(text, "(?m)^" + field)
        self.assertEqual(re.findall(r"(?m)^\s*(\d+)\.\s+.+$", text), ["1", "2"])

    def test_evidence_template(self):
        text = read("templates/EVIDENCE.md")
        self.assertTrue(text.startswith("# EXHIBIT — "))
        for field in ("Fingerprint:", "Completed:", "VERDICT:", "Check by hand:", "Needs:"):
            self.assertRegex(text, "(?m)^" + field)
        self.assertIn("| # | Criterion | Check | Result | Proof |", text)


class ReferenceTest(unittest.TestCase):
    def test_each_reference_has_a_data_and_a_ui_example(self):
        for name in REFERENCES:
            text = read("references/" + name)
            self.assertRegex(text, r"(?m)^## Example 1: data", name)
            self.assertRegex(text, r"(?m)^## Example 2: UI", name)

    def test_example_tables_follow_the_rules(self):
        tables = list(example_tables())
        self.assertEqual(len(tables), 4)
        for name, rows, block in tables:
            with self.subTest(file=name, block=block[:60]):
                self.assertTrue(all(len(row) == 5 for row in rows))
                results = [row[3] for row in rows]
                for result in results:
                    self.assertRegex(result, RESULT)
                verdict = re.search(r"(?m)^VERDICT: (.+)$", block).group(1)
                self.assertEqual(verdict, expected_verdict(results))
                by_hand = re.search(r"(?m)^Check by hand: (.+)$", block)
                listed = by_hand.group(1).split(", ") if by_hand else []
                self.assertEqual(listed, [r[0] for r in rows if r[3].startswith("UNVERIFIED")])


if __name__ == "__main__":
    unittest.main()
