"""Open the documents with LibreOffice, as someone on Linux or a Mac would."""
import shutil
import subprocess
import unittest

from tests.helpers import ROOT, temp_dir

from exhibit_core import docx, testdocs
from exhibit_core.markdown import parse
from exhibit_core.testdocs import RESULTS
from tests.test_docx import png
from tests.test_testdocs import DocsCase

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


@unittest.skipUnless(SOFFICE, "LibreOffice isn't installed")
class LibreOfficeTest(DocsCase):
    def convert(self, path, kind):
        out = temp_dir(self)
        subprocess.run(
            [SOFFICE, "-env:UserInstallation=" + (out / "profile").as_uri(), "--headless",
             "--convert-to", kind, "--outdir", str(out), str(path)],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
        )
        return out / (path.stem + "." + kind.split(":")[0])

    def save_with_libreoffice(self):
        shutil.copyfile(str(self.convert(self.workbook, "xlsx:Calc MS Excel 2007 XML")), str(self.workbook))

    def test_opens_the_word_documents(self):
        text = "# Shop\n\n## How\n\n1. First `step`\n\n| Part | Job |\n|---|---|\n| Web | Sells |\n\n![The shop](a.png)\n\n" \
               "```mermaid\nflowchart LR\n a[Customer] -->|buys| b[(Orders)]\n```\n"
        path = temp_dir(self) / "Shop.docx"
        path.write_bytes(docx.pack(docx.build(parse(text), {"a.png": png(200, 100)})))
        found = self.convert(path, "txt:Text").read_text(encoding="utf-8-sig")
        for wanted in ("Shop", "First step", "Sells", "Figure 1: The shop"):
            self.assertIn(wanted, found)
        for path in sorted((ROOT / "docs").glob("*/*.docx")):
            self.assertGreater(self.convert(path, "pdf").stat().st_size, 10000, path.name)

    def test_saving_without_changes(self):
        self.save_with_libreoffice()
        self.assertEqual(testdocs.check(self.root)[0], [])
        self.assertEqual(testdocs.build(self.root), ([], False))

    def test_entered_results_are_read_back(self):
        def fill_in(book):
            book.set(RESULTS, "TC-003", "Result", "PASS")
            book.set(RESULTS, "TC-003", "Tester", "Sam Lee")
        self.edit_workbook(fill_in)
        self.save_with_libreoffice()
        testdocs.build(self.root)
        item = testdocs.load(self.root).rounds[0]["results"][2]
        self.assertEqual((item["Result"], item["Tester"]), ("PASS", "Sam Lee"))


if __name__ == "__main__":
    unittest.main()
