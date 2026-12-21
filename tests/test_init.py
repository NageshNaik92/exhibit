import unittest

from tests.helpers import ROOT, cli, temp_repo, write

from exhibit_core import config, init


class InitTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_repo(self)

    def read(self, name):
        return (self.root / name).read_text(encoding="utf-8")

    def test_sets_up_a_project(self):
        done = init.init(self.root, docs=False)
        self.assertEqual(len(done), 3, done)
        self.assertEqual(config.settings(self.root), (config.DEFAULTS, None))
        self.assertEqual(self.read("exhibit.yml"), init.starter(init.EXAMPLE.read_text(encoding="utf-8")))
        self.assertEqual(self.read(".evidence/.gitignore"), init.EVIDENCE_GITIGNORE.read_text(encoding="utf-8"))
        self.assertEqual(self.read(".gitignore"), "ignored.txt\n\n# Exhibit's ledger of commands, which stays on this computer\n"
                                                  ".evidence/.ledger/\n# Your own choice of skills for Exhibit\nexhibit.local.yml\n")

    def test_the_examples_rules_are_only_comments(self):
        example = config.parse(init.EXAMPLE.read_text(encoding="utf-8"))
        started = config.parse(init.starter(init.EXAMPLE.read_text(encoding="utf-8")))
        for rule in ("keys", "reconcile", "never_done_if"):
            self.assertTrue(example["data"][rule])
            self.assertIsNone(started["data"].pop(rule))
            example["data"].pop(rule)
        self.assertEqual(started, example)
        self.assertIn("    # fct_orders: order_id\n", init.starter(init.EXAMPLE.read_text(encoding="utf-8")))

    def test_twice_changes_nothing(self):
        init.init(self.root, docs=False)
        files = {name: self.read(name) for name in ("exhibit.yml", ".gitignore", ".evidence/.gitignore")}
        done = init.init(self.root, docs=False)
        self.assertTrue(all("already" in line for line in done), done)
        self.assertEqual({name: self.read(name) for name in files}, files)

    def test_sharing_the_task_folders(self):
        init.init(self.root, share_evidence=True, docs=False)
        self.assertIs(config.settings(self.root)[0]["commit_evidence"], True)
        lines = self.read(".evidence/.gitignore").splitlines()
        self.assertNotIn("/*", lines)
        self.assertIn("/.ledger/", lines)

    def test_leaves_what_is_there(self):
        write(self.root / "exhibit.yml", "evidence_dir: proof\ncommit_evidence: true\n")
        write(self.root / "proof" / ".gitignore", "/*\n!/.gitignore\n")
        write(self.root / ".gitignore", "keep.me")
        done = init.init(self.root, docs=False)
        self.assertEqual(self.read("exhibit.yml"), "evidence_dir: proof\ncommit_evidence: true\n")
        self.assertEqual(self.read("proof/.gitignore"), "/*\n!/.gitignore\n")
        self.assertIn("says to share them", done[1])
        self.assertEqual(self.read(".gitignore"), "keep.me\n\n# Exhibit's ledger of commands, which stays on this computer\n"
                                                  "proof/.ledger/\n# Your own choice of skills for Exhibit\nexhibit.local.yml\n")

    def test_a_bad_settings_file_is_reported(self):
        write(self.root / "exhibit.yml", "gate:\n   mode: warn\n")
        done = init.init(self.root, docs=False)
        self.assertIn("already there", done[0])
        self.assertIn("Problem: exhibit.yml, line 2", done[1])
        self.assertTrue((self.root / ".evidence" / ".gitignore").is_file())

    def test_from_the_command_line_with_the_documents(self):
        done = cli(self.root, "init")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Created exhibit.yml", done.stdout)
        self.assertIn("Created in docs/", done.stdout)
        for name in ("docs/testing/requirements.csv", "docs/testing/Test-Cases.xlsx", "docs/architecture/Architecture.md"):
            self.assertTrue((self.root / name).is_file(), name)
        again = cli(self.root, "init", "--no-docs")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("Created", again.stdout)


class CommandsTest(unittest.TestCase):
    def read(self, name):
        text = (ROOT / "commands" / (name + ".md")).read_text(encoding="utf-8")
        _, front, body = text.split("---", 2)
        return dict(line.split(": ", 1) for line in front.strip().splitlines()), body

    def test_each_command_runs_exhibit(self):
        for name, command in (("report", "exhibit.py\" report"), ("pr", "exhibit.py\" report --pr"), ("init", "exhibit.py\" init")):
            with self.subTest(command=name):
                front, body = self.read(name)
                self.assertTrue(front["description"])
                self.assertIn('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/' + command, body)
                self.assertIn("`py -3`", body)
                self.assertNotIn("!`", body)  # nothing runs before the user sees it

    def test_nothing_outside_the_project_changes_without_asking(self):
        _, body = self.read("pr")
        self.assertIn("Only if the user says yes", body)
        self.assertIn("Never replace the description", body)
        _, body = self.read("init")
        self.assertIn("Show, but don't write", body)
        self.assertIn('"extraKnownMarketplaces"', body)
        self.assertIn('"exhibit@nageshnaik92": true', body)
        self.assertIn("Don't commit anything", body)

    def test_report_says_when_there_is_nothing(self):
        _, body = self.read("report")
        self.assertIn("No evidence yet for this repo. Want me to verify the last task?", body)


if __name__ == "__main__":
    unittest.main()
