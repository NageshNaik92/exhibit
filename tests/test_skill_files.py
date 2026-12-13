import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
REFERENCES = ("evidence-format.md", "verdicts.md", "red-flags.md")
CRITERION = re.compile(r"(?m)^\s*(\d+)\.\s+(.+)$")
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
        self.assertEqual([number for number, _ in CRITERION.findall(text)], ["1", "2"])

    def test_criteria_template_shows_the_keep_tag(self):
        tagged = [c.startswith("[keep] ") for _, c in CRITERION.findall(read("templates/CRITERIA.md"))]
        self.assertEqual(tagged, [True, False])

    def test_checks_template(self):
        text = read("templates/CHECKS.md")
        self.assertTrue(text.startswith("# Exhibit checks"))
        self.assertIn("| Criterion | Command | Pass when | Added by |", text)

    def test_evidence_template(self):
        text = read("templates/EVIDENCE.md")
        self.assertTrue(text.startswith("# EXHIBIT — "))
        for field in ("Fingerprint:", "Completed:", "VERDICT:", "Need to check separately:", "Needs:"):
            self.assertRegex(text, "(?m)^" + field)
        self.assertIn("| # | Criterion | Check | Result | Proof |", text)


class NamingTest(unittest.TestCase):
    def test_every_template_records_who_did_it(self):
        for name in ("CRITERIA.md", "EVIDENCE.md"):
            self.assertRegex(read("templates/" + name), r"(?m)^By: <the user's name>$", name)

    def test_name_sources_are_in_the_same_order_everywhere(self):
        skill = read("SKILL.md").split("**Record who did it.**")[1]
        guide = read("references/evidence-format.md").split("- `By:` is")[1].splitlines()[0]
        for text, sources in (
            (skill, ("1. The Git name", "2. The name the user has given", "3. Their computer login", "4. `unknown`")),
            (guide, ("from Git first", "told you", "computer login", "`unknown`")),
        ):
            positions = [text.find(source) for source in sources]
            self.assertNotIn(-1, positions)
            self.assertEqual(positions, sorted(positions))

    def test_only_three_source_labels_are_allowed(self):
        for name in ("SKILL.md", "references/evidence-format.md"):
            labels = set(re.findall(r"\((from [a-z ]+|computer login)\)", read(name)))
            self.assertEqual(labels, {"from chat", "from profile", "computer login"}, name)

    def test_example_folder_names_match_the_pattern(self):
        # F03 finds task folders with this pattern.
        found = re.findall(r"\.evidence/(\d[^/]*)/", read("SKILL.md"))
        self.assertTrue(found)
        for folder in found:
            self.assertRegex(folder, r"\A\d{8}-\d{4}-[a-z0-9-]+\Z")

    def test_checks_file_is_never_inside_a_task_folder(self):
        for path in SKILL_DIR.rglob("*"):
            if path.is_file():
                for found in re.findall(r"\S*/CHECKS\.md", path.read_text(encoding="utf-8")):
                    self.assertRegex(found, r"(\.evidence|templates)/CHECKS\.md$", str(path))

    def test_old_follow_up_label_is_gone(self):
        for path in SKILL_DIR.rglob("*.md"):
            self.assertNotIn("check by hand", path.read_text(encoding="utf-8").lower(), str(path))


class SharingTest(unittest.TestCase):
    SHARED = ["CHECKS.md", "checks/fct_orders-keys.sql"]
    PRIVATE = [
        "task/CRITERIA.md", "task/EVIDENCE.md", "task/logs/a.log", "task/q/a.csv", "task/shots/a.png",
    ]
    LEDGER = [".ledger/session.jsonl"]

    def offered_by_git(self, rules):
        """Return the files under .evidence/ that `git add .` would pick up."""
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(repo), True)
        for name in self.SHARED + self.PRIVATE + self.LEDGER:
            path = repo / ".evidence" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x", encoding="utf-8")
        (repo / ".evidence" / ".gitignore").write_text(rules, encoding="utf-8")
        subprocess.check_call(["git", "init", "-q"], cwd=str(repo))
        out = subprocess.check_output(
            ["git", "-c", "core.excludesFile=", "ls-files", "--others", "--exclude-standard"],
            cwd=str(repo),
        )
        prefix = ".evidence/"
        names = [line[len(prefix):] for line in out.decode("utf-8").splitlines()]
        return sorted(n for n in names if n != ".gitignore")

    def test_shares_only_the_combined_checks(self):
        self.assertEqual(self.offered_by_git(read("templates/evidence.gitignore")), sorted(self.SHARED))

    def test_deleting_the_marked_lines_shares_the_task_folders(self):
        head, rest = read("templates/evidence.gitignore").split("delete the next two lines.\n")
        rules = head + "\n" + "".join(rest.splitlines(True)[2:])
        self.assertEqual(self.offered_by_git(rules), sorted(self.SHARED + self.PRIVATE))


class ReferenceTest(unittest.TestCase):
    def test_each_reference_has_a_data_and_a_ui_example(self):
        for name in REFERENCES:
            text = read("references/" + name)
            self.assertRegex(text, r"(?m)^## Example 1: data", name)
            self.assertRegex(text, r"(?m)^## Example 2: UI", name)

    def test_keep_tag_is_only_used_in_criteria(self):
        example = read("references/evidence-format.md").split("```markdown\n")[1].split("```")[0]
        self.assertEqual(
            CRITERION.findall(example),
            [("1", "[keep] fct_orders has one row per order_id"),
             ("2", "fct_orders row count matches the baseline")],
        )
        for name, rows, _ in example_tables():
            self.assertFalse(any("[keep]" in cell for row in rows for cell in row), name)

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
                separate = re.search(r"(?m)^Need to check separately: (.+)$", block)
                items = separate.group(1).split("; ") if separate else []
                listed = [re.match(r"#(\d+) \S", item).group(1) for item in items]
                self.assertEqual(listed, [r[0] for r in rows if r[3].startswith("UNVERIFIED")])


if __name__ == "__main__":
    unittest.main()
