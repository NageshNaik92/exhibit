import json
import re
import unittest

from tests.helpers import ROOT, cli, temp_dir, temp_repo, write

from exhibit_core import config, ledger, report
from exhibit_core.config import ConfigError, parse
from exhibit_core.fingerprint import fingerprint
from exhibit_core.paths import evidence_dir

EXAMPLE = ROOT / "exhibit.example.yml"


class ParseTest(unittest.TestCase):
    def test_reads_the_example(self):
        data = parse(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(data["gate"], {"mode": "block", "max_blocks_per_request": 3})
        self.assertEqual(data["data"]["dbt_select"], "state:modified+")
        self.assertEqual(data["data"]["reconcile"], [{"model": "fct_orders", "against": "stg_orders", "key": "order_id",
                                                      "tolerance": 0}])
        self.assertEqual(data["data"]["never_done_if"], [{"nulls_in": ["customer_id"]},
                                                         {"duplicate_keys_in": ["fct_orders.order_id"]}])
        self.assertEqual(data["ui"]["viewports"], ["desktop"])
        self.assertIs(data["commit_evidence"], False)

    def test_the_example_matches_the_defaults(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        data = parse(text)
        for key, value in config.DEFAULTS.items():
            if value is None:  # off unless set: shown as a comment
                self.assertIn("\n# %s: " % key, text, key)
            else:
                self.assertEqual(data[key], value, key)

    def test_values(self):
        data = parse("""
a: 'it''s # not a comment'   # but this is
b: "say \\"hi\\""
c: [1, 2.5, "x, y", true]
d: ~
e: plain text
f: -3
g:
- one
- two
h:
  - name: x
    size: 2
  -
    name: y
i: []
""")
        self.assertEqual(data, {"a": "it's # not a comment", "b": 'say "hi"', "c": [1, 2.5, "x, y", True], "d": None,
                                "e": "plain text", "f": -3, "g": ["one", "two"],
                                "h": [{"name": "x", "size": 2}, {"name": "y"}], "i": []})

    def test_empty(self):
        self.assertIsNone(parse("# nothing\n\n"))

    def test_problems_name_the_line(self):
        for text, line, words in (
            ("gate:\n   mode: warn\n", 2, "indented by 3 spaces"),
            ("gate:\n\tmode: warn\n", 2, "tab"),
            ("a: 1\nb: {c: 2}\n", 2, "can't read"),
            ("a: 'open\n", 1, "isn't closed"),
            ("a: 1\na: 2\n", 2, "repeats a"),
            ("a: b: c\n", 1, "second colon"),
            ("just words\n", 1, "isn't a setting"),
            ("a:\n    b: 1\n", 2, "too far"),
            ("a: 1\n  b: 2\n", 2, "already has a value"),
            ("a: [1, [2]]\n", 1, "inside a list"),
            ("  a: 1\n", 1, "first setting"),
            ("a: &anchor 1\n", 1, "can't read"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(ConfigError) as caught:
                    parse(text)
                self.assertEqual(caught.exception.line, line)
                self.assertIn(words, str(caught.exception))
                self.assertIn("line %d" % line, str(caught.exception))


class LoadTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)

    def problem(self, text, name="exhibit.yml"):
        write(self.root / name, text)
        values, problem = config.settings(self.root)
        self.assertEqual(values, config.DEFAULTS)  # a bad file changes nothing
        return problem

    def test_no_file(self):
        self.assertEqual(config.settings(self.root), (config.DEFAULTS, None))

    def test_json_has_the_same_shape(self):
        data = parse(EXAMPLE.read_text(encoding="utf-8"))
        write(self.root / "exhibit.json", json.dumps(data))
        self.assertEqual(config.load(self.root), data)

    def test_settings_used_by_the_scripts(self):
        write(self.root / "exhibit.yml", "evidence_dir: ./proof/\ncommit_evidence: true\ngate:\n  mode: warn\n")
        values, problem = config.settings(self.root)
        self.assertIsNone(problem)
        self.assertEqual(values, {"evidence_dir": "proof", "commit_evidence": True,
                                  "gate": {"mode": "warn", "max_blocks_per_request": 3}, "limits": config.DEFAULTS["limits"],
                                  "rounds": {"keep": 5, "parallel": 4}, "shell": None, "reuse": [], "documents": True})
        write(self.root / "exhibit.yml", "rounds:\n  keep: 0\n")
        self.assertEqual(config.settings(self.root)[0]["rounds"], {"keep": 0, "parallel": 4})

    def test_bad_values(self):
        for text, words in (
            ("gate:\n  mode: sometimes\n", "block or warn"),
            ("gate:\n  max_blocks_per_request: 0\n", "1 to 8"),
            ("gate:\n  max_blocks_per_request: 9\n", "1 to 8"),
            ("gate:\n  max_blocks_per_request: true\n", "1 to 8"),
            ("gate: warn\n", "must hold"),
            ("evidence_dir: ../elsewhere\n", "inside the project"),
            ("evidence_dir: /tmp/x\n", "inside the project"),
            ("evidence_dir: C:/x\n", "inside the project"),
            ("evidence_dir: .git\n", "inside the project"),
            ("commit_evidence: sometimes\n", "true or false"),
            ("rounds:\n  keep: -1\n", "rounds.keep must be a whole number"),
            ("rounds:\n  keep: true\n", "rounds.keep must be a whole number"),
            ("rounds:\n  kept: 3\n", "rounds can only have keep and parallel"),
            ("rounds:\n  parallel: 0\n", "rounds.parallel must be a whole number from 1 to 32"),
            ("rounds:\n  parallel: 40\n", "rounds.parallel must be a whole number from 1 to 32"),
            ("version: 2\n", "version must be 1"),
            ("- a\n- b\n", "list of settings"),
        ):
            with self.subTest(text=text):
                self.assertIn(words, self.problem(text))

    def test_bad_json_and_two_files(self):
        self.assertIn("isn't valid JSON", self.problem("{gate: 1}", "exhibit.json"))
        write(self.root / "exhibit.yml", "gate:\n  mode: warn\n")
        self.assertIn("Keep only one", config.settings(self.root)[1])


class EvidenceFolderTest(unittest.TestCase):
    """evidence_dir moves everything that the scripts keep in .evidence/."""

    def setUp(self):
        self.root = temp_repo(self)
        write(self.root / "exhibit.yml", "evidence_dir: proof\n")

    def test_everything_uses_it(self):
        self.assertEqual(evidence_dir(self.root), self.root / "proof")
        self.assertEqual(ledger.ledger_path(self.root, "s1").parent, self.root / "proof" / ".ledger")
        before = fingerprint(self.root)
        task = write(self.root / "proof" / "20261216-0900-test-x" / "EVIDENCE.md", "# EXHIBIT\n\nVERDICT: DONE\n").parent
        self.assertEqual(fingerprint(self.root), before)
        self.assertIn(task.name, report.render_latest(self.root))

    def test_writing_evidence_is_not_work(self):
        line = ledger.describe({"hook_event_name": "PostToolUse", "session_id": "s1", "tool_name": "Write",
                                "tool_input": {"file_path": "proof/x/EVIDENCE.md"}, "tool_response": {}}, self.root)
        self.assertEqual((line["changes_files"], line["evidence"]), (False, True))  # not work
        self.assertFalse(ledger.changes_files("duckdb -csv dev.duckdb -c 'select 1' > proof/x/q/01.csv", self.root))
        self.assertTrue(ledger.changes_files("duckdb -csv dev.duckdb -c 'select 1' > out.csv", self.root))


class CommandLineTest(unittest.TestCase):
    def test_config(self):
        root = temp_dir(self)
        done = cli(root, "config")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("default settings", done.stdout)
        write(root / "exhibit.yml", "gate:\n  mode: warn\n  max_blocks_per_request: 2\n")
        done = cli(root, "config")
        self.assertEqual(done.returncode, 0)
        self.assertIn("exhibit.yml is valid", done.stdout)
        self.assertIn("Stop gate: warn, sending a request back at most 2 times", done.stdout)
        write(root / "exhibit.yml", "gate:\n   mode: warn\n")
        done = cli(root, "config")
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stdout, re.escape("Problem: exhibit.yml, line 2:"))


class GuideTest(unittest.TestCase):
    def test_the_guide_covers_every_setting_in_the_example(self):
        guide = (ROOT / "skills" / "exhibit" / "references" / "config.md").read_text(encoding="utf-8")
        data = parse(EXAMPLE.read_text(encoding="utf-8"))
        names = []
        for key, value in data.items():
            if key == "version":
                continue
            if isinstance(value, dict):
                names += ["%s.%s" % (key, inner) for inner in value]
            else:
                names.append(key)
        for name in names:
            with self.subTest(setting=name):
                self.assertTrue(name in guide or name.replace("data.defaults", "data.defaults.") in guide, name)
        self.assertIn("Never change it to get past a check or the stop gate", guide)

    def test_the_skill_links_the_guide(self):
        skill = (ROOT / "skills" / "exhibit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(references/config.md)", skill)
        self.assertIn("loosen `exhibit.yml`", skill)


if __name__ == "__main__":
    unittest.main()
