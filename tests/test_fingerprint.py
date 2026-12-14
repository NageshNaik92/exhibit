import os
import subprocess
import unittest
from unittest import mock

from tests.helpers import git, temp_dir, temp_repo, write

from exhibit_core import fingerprint as module
from exhibit_core.fingerprint import UNAVAILABLE, fingerprint, fingerprint_details, matches


class GitFingerprintTest(unittest.TestCase):
    def setUp(self):
        self.repo = temp_repo(self)
        self.before = fingerprint(self.repo)

    def assertChanged(self):
        after = fingerprint(self.repo)
        self.assertRegex(after, r"\A[0-9a-f]{64}\Z")
        self.assertNotEqual(after, self.before)

    def test_is_stable(self):
        self.assertRegex(self.before, r"\A[0-9a-f]{64}\Z")
        self.assertEqual(fingerprint(self.repo), self.before)

    def test_evidence_files_are_ignored(self):
        write(self.repo / ".evidence" / "20261213-0900-x" / "EVIDENCE.md", "one")
        self.assertEqual(fingerprint(self.repo), self.before)

    def test_tracked_evidence_files_are_ignored(self):
        checks = write(self.repo / ".evidence" / "CHECKS.md", "one")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "checks")
        before = fingerprint(self.repo)
        write(checks, "two")
        self.assertEqual(fingerprint(self.repo), before)

    def test_ignored_files_are_ignored(self):
        write(self.repo / "ignored.txt", "x")
        self.assertEqual(fingerprint(self.repo), self.before)

    def test_editing_a_tracked_file(self):
        write(self.repo / "app.py", "print(2)\n")
        self.assertChanged()

    def test_staging_an_edit(self):
        write(self.repo / "app.py", "print(2)\n")
        git(self.repo, "add", "-A")
        self.assertChanged()

    def test_deleting_a_tracked_file(self):
        (self.repo / "app.py").unlink()
        self.assertChanged()

    def test_changing_a_binary_twice(self):
        write(self.repo / "image.bin", b"\x00\x01\x03")
        self.assertChanged()
        self.before = fingerprint(self.repo)
        write(self.repo / "image.bin", b"\x00\x01\x04")
        self.assertChanged()

    def test_adding_then_editing_an_untracked_file(self):
        new = write(self.repo / "café notes.txt", "one")
        self.assertChanged()
        self.before = fingerprint(self.repo)
        write(new, "two")
        self.assertChanged()

    def test_committing_does_not_change_it(self):
        write(self.repo / "app.py", "print(2)\r\n")
        write(self.repo / "sub" / "caf\u00e9.txt", "new")
        (self.repo / "image.bin").unlink()
        if os.name != "nt":
            os.symlink("app.py", str(self.repo / "link"))
            os.chmod(str(self.repo / "app.py"), 0o755)
        self.assertChanged()
        before = fingerprint(self.repo)
        git(self.repo, "add", "-A")
        self.assertEqual(fingerprint(self.repo), before, "staged")
        git(self.repo, "commit", "-qm", "edit")
        self.assertEqual(fingerprint(self.repo), before, "committed")

    def test_test_documents_are_ignored(self):
        write(self.repo / "docs" / "testing" / "requirements.csv", "ID")
        self.assertEqual(fingerprint(self.repo), self.before)
        write(self.repo / "docs" / "guide.md", "x")
        self.assertChanged()

    def test_conflicted_files_do_not_break_it(self):
        git(self.repo, "checkout", "-qb", "other")
        write(self.repo / "app.py", "print(3)\n")
        git(self.repo, "commit", "-qam", "three")
        git(self.repo, "checkout", "-q", "-")
        write(self.repo / "app.py", "print(4)\n")
        git(self.repo, "commit", "-qam", "four")
        self.assertRaises(subprocess.CalledProcessError, git, self.repo, "merge", "other")
        self.assertChanged()

    def test_before_the_first_commit(self):
        repo = temp_dir(self)
        git(repo, "init", "-q")
        app = write(repo / "app.py", "print(1)\n")
        git(repo, "add", "-A")
        before = fingerprint(repo)
        self.assertRegex(before, r"\A[0-9a-f]{64}\Z")
        write(app, "print(2)\n")
        self.assertNotEqual(fingerprint(repo), before)


class GitFailureTest(unittest.TestCase):
    def test_unavailable_when_git_is_missing_or_slow(self):
        repo = temp_repo(self)
        for error in (OSError("no git"), subprocess.TimeoutExpired("git", 10)):
            with mock.patch.object(module.subprocess, "run", side_effect=error):
                self.assertEqual(fingerprint(repo), UNAVAILABLE)

    def test_unavailable_when_the_repo_cannot_be_read(self):
        folder = temp_dir(self)
        write(folder / ".git", "not a real repo")
        self.assertEqual(fingerprint(folder), UNAVAILABLE)


class PlainFolderTest(unittest.TestCase):
    def setUp(self):
        self.folder = temp_dir(self)
        write(self.folder / "app.py", "print(1)\n")

    def test_changes_only_for_files_that_matter(self):
        before = fingerprint(self.folder)
        for skipped in (".evidence", "docs/testing", "node_modules", "target", ".venv"):
            write(self.folder / skipped / "file.txt", "x")
        self.assertEqual(fingerprint(self.folder), before)
        write(self.folder / "sub" / "new.py", "x")
        self.assertNotEqual(fingerprint(self.folder), before)

    def test_changes_with_the_modified_time(self):
        before = fingerprint(self.folder)
        os.utime(str(self.folder / "app.py"), (1000, 1000))
        self.assertNotEqual(fingerprint(self.folder), before)

    def test_partial_when_there_are_too_many_files(self):
        self.assertFalse(fingerprint_details(self.folder)[1])
        write(self.folder / "b.py", "x")
        with mock.patch.object(module, "MAX_FILES", 1):
            self.assertTrue(fingerprint_details(self.folder)[1])


class MatchesTest(unittest.TestCase):
    def test_accepts_a_shortened_fingerprint(self):
        full = "3f9a1c0b7e42" + "0" * 52
        self.assertTrue(matches(full, full))
        self.assertTrue(matches("3F9A1C0B7E42", full))
        for wrong in ("3f9a1c0b7e4", "", None, UNAVAILABLE, "3f9a1c0b7e43"):
            self.assertFalse(matches(wrong, full), wrong)
        self.assertFalse(matches(UNAVAILABLE, UNAVAILABLE))


if __name__ == "__main__":
    unittest.main()
