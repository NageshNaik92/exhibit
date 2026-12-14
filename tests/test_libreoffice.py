"""Open and save the workbook with LibreOffice, as someone on Linux or a Mac would."""
import shutil
import subprocess
import unittest

from tests.helpers import temp_dir

from exhibit_core import testdocs
from exhibit_core.testdocs import RESULTS
from tests.test_testdocs import DocsCase

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


@unittest.skipUnless(SOFFICE, "LibreOffice isn't installed")
class LibreOfficeTest(DocsCase):
    def save_with_libreoffice(self):
        out = temp_dir(self)
        subprocess.run(
            [SOFFICE, "-env:UserInstallation=" + (out / "profile").as_uri(), "--headless",
             "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", str(out), str(self.workbook)],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
        )
        shutil.copyfile(str(out / testdocs.WORKBOOK), str(self.workbook))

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
