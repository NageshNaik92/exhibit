import os
import time
import unittest

from tests.helpers import temp_dir, temp_repo, write

from exhibit_core.paths import evidence_dir, latest_task, repo_root, task_dirs


class PathsTest(unittest.TestCase):
    def test_repo_root_from_a_subfolder(self):
        repo = temp_repo(self)
        (repo / "a" / "b").mkdir(parents=True)
        self.assertTrue(os.path.samefile(str(repo_root(repo / "a" / "b")), str(repo)))

    def test_repo_root_outside_git_is_the_folder_itself(self):
        folder = temp_dir(self)
        self.assertEqual(repo_root(folder), folder)

    def test_evidence_dir_default_and_configured(self):
        folder = temp_dir(self)
        self.assertEqual(evidence_dir(folder), folder / ".evidence")
        self.assertEqual(evidence_dir(folder, {"evidence_dir": "proof"}), folder / "proof")


class TaskDirsTest(unittest.TestCase):
    def setUp(self):
        self.evidence = temp_dir(self) / ".evidence"

    def make(self, name, modified=None):
        folder = self.evidence / name
        folder.mkdir(parents=True)
        if modified:
            os.utime(str(folder), (modified, modified))
        return folder

    def test_no_evidence_folder(self):
        self.assertEqual(task_dirs(self.evidence), [])
        self.assertIsNone(latest_task(self.evidence))

    def test_newest_first_and_other_names_ignored(self):
        self.make("20261213-0900-priya-shah-first")
        self.make("20261214-0800-sam-lee-second")
        for other in (".ledger", "checks", "20261213-first", "20261213-0900-Upper"):
            self.make(other)
        write(self.evidence / "20261215-0900-a-file", "x")
        self.assertEqual(
            [p.name for p in task_dirs(self.evidence)],
            ["20261214-0800-sam-lee-second", "20261213-0900-priya-shah-first"],
        )

    def test_same_minute_is_ordered_by_last_change(self):
        self.make("20261213-0900-zoe-old", modified=1000)
        self.make("20261213-0900-adam-new", modified=2000)
        self.assertEqual(latest_task(self.evidence).name, "20261213-0900-adam-new")

    def test_latest_since(self):
        self.make("20261213-0900-sam-lee-task")
        start = time.mktime((2026, 12, 13, 9, 0, 0, 0, 0, -1))
        self.assertIsNotNone(latest_task(self.evidence, since=start - 3600))
        self.assertIsNotNone(latest_task(self.evidence, since=start + 30), "same minute counts as after")
        self.assertIsNone(latest_task(self.evidence, since=start + 60))


if __name__ == "__main__":
    unittest.main()
