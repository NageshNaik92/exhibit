import json
import re
import unittest

from tests.helpers import ROOT, temp_dir, write

from exhibit_core.evidence import expected_verdict, parse_criteria, parse_evidence, validate_task

FIXTURES = ROOT / "tests" / "fixtures" / "evidence"
CODES = {
    "NO_TABLE", "NO_VERDICT", "BAD_RESULT", "VERDICT_MISMATCH",
    "MISSING_PROOF", "UNCOVERED_CRITERIA", "UNVERIFIED_NO_REASON",
}


class CriteriaTest(unittest.TestCase):
    def parse(self, text):
        return parse_criteria(write(temp_dir(self) / "CRITERIA.md", text))

    def test_reads_items_keep_tags_and_changes(self):
        criteria = self.parse(
            "# Criteria — Sample\nCreated: now\nBy: Priya Shah\nRequest: Sample\n\n"
            "1. [keep] One row per key\n2. Count matches\n3.   [KEEP]   Spaced  \n4. [Keep]No space\n"
            "7. Mentions [keep] later\n\n"
            "Baselines: q/00-baseline.csv\nChanged: #7 added; new need\nChanged: #2 reworded\n\n9. Not a criterion\n"
        )
        self.assertEqual(criteria.numbers, [1, 2, 3, 4, 7])
        self.assertEqual(criteria.items[1], "One row per key")
        self.assertEqual(criteria.items[3], "Spaced")
        self.assertEqual(criteria.items[4], "No space")
        self.assertEqual(criteria.items[7], "Mentions [keep] later")
        self.assertEqual(criteria.keep, {1, 3, 4})
        self.assertEqual(criteria.changed, ["#7 added; new need", "#2 reworded"])

    def test_windows_line_endings_and_byte_order_mark(self):
        criteria = self.parse(b"\xef\xbb\xbfRequest: x\r\n\r\n1. [keep] A\r\n2. B\r\n\r\nBaselines: n/a\r\n")
        self.assertEqual(criteria.items, {1: "A", 2: "B"})
        self.assertEqual(criteria.keep, {1})

    def test_baselines_may_come_first(self):
        for start in ("Request: x\nBaselines: n/a\n", "Task: x\nBaselines: n/a\n\nCriteria:\n"):
            # A Changed: line between two criteria must not hide the ones after it. Another list starts again at 1.
            for line in ("Changed: #2 added", "   Changed: #2 reworded", "Baselines: none (new model)"):
                parsed = self.parse(start + "1. A\n2. B\n%s\n3. C\n4. D\n\nNotes\n1. Not a criterion\n7. Nor this\n" % line)
                self.assertEqual(parsed.items, {1: "A", 2: "B", 3: "C", 4: "D"})


class EvidenceTest(unittest.TestCase):
    def test_reads_a_loosely_formatted_file(self):
        evidence = parse_evidence(FIXTURES / "good-loose-format" / "input" / "EVIDENCE.md")
        self.assertEqual(evidence.fingerprint, "3F9A1C0B7E42")
        self.assertEqual(evidence.verdict, "DONE WITH 1 UNVERIFIED")
        self.assertEqual(evidence.check_by_hand, [2])
        first, second = evidence.rows
        self.assertEqual((first.num, first.result, first.reason), (1, "PASS", None))
        self.assertEqual(first.check, "`cat a | wc -l`")
        self.assertEqual(first.proof_paths, ["logs/01.log"])
        self.assertEqual((second.result, second.reason), ("UNVERIFIED", "no browser (headless) tool"))
        self.assertEqual(second.proof_paths, [], "a web address isn't a proof file")

    def test_follow_up_line_lists_row_numbers_only(self):
        path = write(temp_dir(self) / "EVIDENCE.md", "Need to check separately: #3 phone, 2 sizes; #12 totals\n")
        self.assertEqual(parse_evidence(path).check_by_hand, [3, 12])

    def test_skill_examples_agree_with_their_verdicts(self):
        count = 0
        for name in ("evidence-format.md", "verdicts.md"):
            text = (ROOT / "skills" / "exhibit" / "references" / name).read_text(encoding="utf-8")
            for block in re.findall(r"```markdown\n(.*?)```", text, re.S):
                if "VERDICT:" not in block:
                    continue
                evidence = parse_evidence(write(temp_dir(self) / "EVIDENCE.md", block))
                count += 1
                self.assertEqual(evidence.malformed, [])
                self.assertEqual(evidence.verdict, expected_verdict(evidence.rows))
                unverified = [row.num for row in evidence.rows if row.result == "UNVERIFIED"]
                self.assertEqual(evidence.check_by_hand, unverified)
        self.assertEqual(count, 4)


class ValidateTest(unittest.TestCase):
    def expected(self, folder):
        return json.loads((folder / "expected.json").read_text(encoding="utf-8"))["problems"]

    def test_every_fixture_gives_exactly_its_known_problems(self):
        for folder in sorted(FIXTURES.iterdir()):
            with self.subTest(fixture=folder.name):
                found = [problem.code for problem in validate_task(folder / "input")]
                self.assertEqual(found, self.expected(folder))

    def test_fixtures_cover_every_code(self):
        seen = {code for folder in FIXTURES.iterdir() for code in self.expected(folder)}
        self.assertEqual(seen, CODES)

    def test_messages_name_the_rows(self):
        for fixture, text in (
            ("uncovered-criteria", "criteria #5 have"),
            ("missing-proof", "row #2 cites q/02-recon.csv"),
            ("done-with-fail", "verdict says DONE but row #2 is FAIL"),
        ):
            self.assertIn(text, validate_task(FIXTURES / fixture / "input")[0].message)

    def test_empty_task_folder(self):
        codes = [problem.code for problem in validate_task(temp_dir(self))]
        self.assertEqual(codes, ["NO_TABLE", "NO_VERDICT", "UNCOVERED_CRITERIA"])


if __name__ == "__main__":
    unittest.main()
