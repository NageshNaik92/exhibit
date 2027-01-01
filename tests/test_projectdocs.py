import re
import subprocess
import unittest

from tests.helpers import cli, git, temp_dir, temp_repo, write
from tests.test_docx import png

from exhibit_core import docx, projectdocs
from exhibit_core.fingerprint import fingerprint
from exhibit_core.testdocs import DocsError

GOOD = "# Shop\n\n## Purpose\n\nSells things. See [the code](../../app.py) and [purpose](#purpose).\n\n![The shop](images/shop.png)\n"


class ProjectDocsCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        write(self.root / "app.py", "print('hello')\n")
        self.markdown = write(self.root / "docs" / "architecture" / "Architecture.md", GOOD)
        self.word = self.markdown.with_suffix(".docx")
        write(self.markdown.parent / "images" / "shop.png", png())
        write(self.root / "docs" / "deployment" / "Deployment.md", "# Deploy\n\nCopy it.\n")

    def write(self, text):
        write(self.markdown, text)

    def problems(self):
        return "\n".join(projectdocs.check(self.root)[0])


class BuildTest(ProjectDocsCase):
    def test_builds_once_and_then_only_after_a_change(self):
        self.assertEqual(projectdocs.build(self.root), ["Architecture.docx", "Deployment.docx"])
        self.assertEqual(self.problems(), "")
        before = self.word.read_bytes()
        self.assertEqual(projectdocs.build(self.root), [])
        self.word.unlink()
        projectdocs.build(self.root)
        self.assertEqual(self.word.read_bytes(), before)
        self.write(GOOD + "\nMore.\n")
        self.assertEqual(self.problems(), "", "the Word file is built, not kept in Git, so an old one is only a note")
        self.assertIn("Architecture.docx is out of date", "\n".join(projectdocs.check(self.root)[1]))
        self.assertEqual(projectdocs.build(self.root), ["Architecture.docx"])

    def test_changed_picture_rebuilds_the_document(self):
        projectdocs.build(self.root)
        write(self.markdown.parent / "images" / "shop.png", png(8, 8))
        self.assertEqual(projectdocs.build(self.root), ["Architecture.docx"])

    def test_windows_line_endings_do_not_matter(self):
        projectdocs.build(self.root)
        self.markdown.write_bytes(self.markdown.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(projectdocs.build(self.root), [])

    def test_document_changed_by_hand_is_not_overwritten(self):
        projectdocs.build(self.root)
        parts = docx.read_parts(self.word.read_bytes())
        parts["word/document.xml"] = parts["word/document.xml"].replace(b"Sells things", b"Sells everything")
        self.word.write_bytes(docx.pack(parts))
        edited = self.word.read_bytes()
        self.assertIn("changed by hand", self.problems())
        self.write(GOOD + "\nMore.\n")
        write(self.root / "docs" / "deployment" / "Deployment.md", "# Deploy\n\nNew.\n")
        deployment = (self.root / "docs" / "deployment" / "Deployment.docx").read_bytes()
        self.assertRaisesRegex(DocsError, "changed by hand", projectdocs.build, self.root)
        self.assertEqual(self.word.read_bytes(), edited)
        self.assertEqual((self.root / "docs" / "deployment" / "Deployment.docx").read_bytes(), deployment, "nothing is half built")
        self.assertEqual(projectdocs.build(self.root, overwrite=True), ["Architecture.docx", "Deployment.docx"])


class CheckTest(ProjectDocsCase):
    def test_each_problem_is_named_with_its_line(self):
        for text, wanted in (
            ("![A](images/none.png)", "images/none.png doesn't exist"),
            ("![](images/shop.png)", "line 1: the picture has no caption"),
            ("![A](https://example.com/a.png)", "save the picture in images/"),
            ("![A](../../app.py)", "isn't a PNG or JPEG"),
            ("\n\n[x](missing.md)", "line 3: the link to missing.md is broken"),
            ("[x](#nowhere)", "no heading matches the link #nowhere"),
            ("```mermaid\npie\n```", "the diagram can't be drawn"),
            ("a <b>bold</b> word", "<b> would show as text"),
            ("```console captured\n$ python app.py\n```", "hasn't been captured yet"),
            ("```console captured 0123456789ab\n$ python app.py\nhi\n```", "was changed by hand"),
        ):
            with self.subTest(text=text):
                self.write(text)
                self.assertIn(wanted, self.problems())

    def test_a_section_left_from_the_template_is_a_note(self):
        self.write("<!-- TODO: the purpose\nof it -->\n\n<!-- TODO: more -->")
        projectdocs.build(self.root)
        self.assertEqual(self.problems(), "")
        self.assertIn("Architecture.md has 2 sections from the template still to write (line 1, 4).",
                      projectdocs.check(self.root)[1][0])

    def test_destructive_capture_is_refused(self):
        self.write("```console captured\n$ rm -rf build\n```")
        self.assertRaisesRegex(DocsError, "because it deletes files", projectdocs.capture, self.root)

    def test_unused_pictures_are_mentioned(self):
        write(self.markdown.parent / "images" / "old.png", png())
        self.assertIn("Architecture.md doesn't use these pictures: old.png.", projectdocs.check(self.root)[1])

    def test_missing_document(self):
        self.markdown.unlink()
        self.assertIn("docs/architecture/Architecture.md doesn't exist", self.problems())


class MaskTest(ProjectDocsCase):
    """Captured output goes into documents shared through Git, so secrets in it are masked."""

    def test_captured_output_is_masked(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        write(self.root / "exhibit.yml", "mask:\n  - cust-[0-9]+\n")
        write(self.root / "app.py", "print('key %s for cust-123')\n" % key)
        self.write(CaptureTest.BLOCK)
        projectdocs.capture(self.root)
        text = self.markdown.read_text(encoding="utf-8")
        self.assertIn("key [masked] for [masked]", text)
        self.assertNotIn(key, text)

    def test_a_failure_message_is_masked(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        write(self.root / "app.py", "raise SystemExit('bad key %s')\n" % key)
        self.write(CaptureTest.BLOCK)
        with self.assertRaises(DocsError) as caught:
            projectdocs.capture(self.root)
        self.assertNotIn(key, str(caught.exception))
        self.assertIn("[masked]", str(caught.exception))


class CaptureTest(ProjectDocsCase):
    BLOCK = "Text\n\n1. Run it:\n   ```console captured\n   $ python app.py\n   ```\n\nAfter\n"

    def test_fills_in_real_output_and_updates_it(self):
        self.write(self.BLOCK)
        projectdocs.capture(self.root)
        text = self.markdown.read_text(encoding="utf-8")
        self.assertRegex(text, r"   ```console captured [0-9a-f]{12}\n   \$ python app.py\n   hello\n   ```\n\nAfter\n\Z")
        projectdocs.build(self.root)
        self.assertEqual(self.problems(), "")
        write(self.root / "app.py", "print('$ goodbye')\n")
        projectdocs.capture(self.root)
        projectdocs.capture(self.root)
        text = self.markdown.read_text(encoding="utf-8")
        self.assertEqual((text.count("goodbye"), text.count("hello")), (1, 0))

    def test_edited_output_is_reported(self):
        self.write(self.BLOCK)
        projectdocs.capture(self.root)
        self.write(self.markdown.read_text(encoding="utf-8").replace("hello", "better"))
        self.assertIn("the output was changed by hand", self.problems())

    def test_failing_command_changes_nothing(self):
        for command, wanted in (("python missing.py", "exit code"), ("no-such-tool-x", "isn't installed")):
            self.write(self.BLOCK + "\n```console captured\n$ %s\n```\n" % command)
            before = self.markdown.read_bytes()
            self.assertRaisesRegex(DocsError, wanted, projectdocs.capture, self.root)
            self.assertEqual(self.markdown.read_bytes(), before)

    def test_private_paths_and_long_output_are_shortened(self):
        write(self.root / "app.py", "import os\nprint(os.getcwd())\nfor i in range(200): print(i)\n")
        self.write(self.BLOCK)
        projectdocs.capture(self.root)
        text = self.markdown.read_text(encoding="utf-8")
        self.assertNotIn(self.root.name, text)
        self.assertIn("more lines", text)
        self.assertLess(len(text.splitlines()), 80)


class SetupTest(unittest.TestCase):
    def test_commands_cover_all_three_documents(self):
        root = temp_repo(self)
        before = fingerprint(root)
        done = cli(root, "docs", "init")
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in ("testing/Test-Cases.xlsx", "architecture/Architecture.docx", "deployment/Deployment.docx"):
            self.assertTrue((root / "docs" / name).is_file(), name)
        self.assertEqual(fingerprint(root), before, "documents aren't code")
        check = cli(root, "docs", "check")
        self.assertIn("Note: Architecture.md has 6 sections from the template still to write (line 5, 9, 13, 17, 21, 25)",
                      check.stdout)
        self.assertNotIn("Problem: Architecture", check.stdout, "a blank section isn't a problem")
        self.assertIn("already set up", cli(root, "docs", "init").stdout)

        for name in ("architecture/Architecture.md", "deployment/Deployment.md"):
            path = root / "docs" / name
            write(path, re.sub(r"<!-- TODO.*?-->", "Written.", path.read_text(encoding="utf-8")))
        check = cli(root, "docs", "check")
        self.assertEqual(check.returncode, 0, "out-of-date Word files are only a note: they aren't kept in Git")
        self.assertIn("Architecture.docx is out of date", check.stdout)
        self.assertIn("Rebuilt: Architecture.docx, Deployment.docx", cli(root, "docs", "build").stdout)
        self.assertEqual(cli(root, "docs", "check").returncode, 0)
        self.assertEqual(fingerprint(root), before)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "docs")
        self.assertEqual(cli(root, "docs", "check").returncode, 0)
        kept = subprocess.check_output(["git", "ls-files", "docs"], cwd=str(root)).decode().split()
        self.assertIn("docs/.gitignore", kept)
        self.assertIn("docs/testing/test-cases.csv", kept)
        self.assertEqual([name for name in kept if name.endswith((".xlsx", ".docx", "Test-Report.md"))], [], "built, not kept")

    def test_existing_documents_are_kept(self):
        root = temp_dir(self)
        path = write(root / "docs" / "architecture" / "Architecture.md", "# Mine\n")
        self.assertIn("Deployment.md", projectdocs.init(root))
        self.assertEqual(path.read_text(encoding="utf-8"), "# Mine\n")

    def test_capture_dry_run_runs_nothing(self):
        root = temp_dir(self)
        path = write(root / "docs" / "architecture" / "Architecture.md", "```console captured\n$ python x.py\n```\n")
        done = cli(root, "docs", "capture", "--dry-run")
        self.assertEqual((done.returncode, done.stdout), (0, "Architecture.md, line 1: python x.py\n"))
        self.assertNotIn("python x.py\n\n", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
