import io
import unittest
import zipfile

from tests.helpers import ROOT  # noqa: F401  (puts scripts/ on the path)

from exhibit_core import xlsx
from exhibit_core.xlsx import Sheet, WorkbookError

NS = 'xmlns="%s" xmlns:r="%s"' % (xlsx.MAIN, xlsx.OFFICE)


def from_another_app(sheet, shared="", styles=""):
    """A workbook laid out the way Excel, LibreOffice and Numbers save it."""
    parts = {
        "xl/workbook.xml": '<workbook %s><sheets><sheet name="One" sheetId="7" r:id="rId9"/></sheets></workbook>' % NS,
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="%s/relationships"><Relationship Id="rId9" Type="x" '
                                      'Target="/xl/worksheets/data.xml"/></Relationships>' % xlsx.PACKAGE,
        "xl/worksheets/data.xml": "<worksheet %s><sheetData>%s</sheetData></worksheet>" % (NS, sheet),
        "xl/sharedStrings.xml": "<sst %s>%s</sst>" % (NS, shared),
        "xl/styles.xml": "<styleSheet %s>%s</styleSheet>" % (NS, styles),
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
    return out.getvalue()


class RoundTripTest(unittest.TestCase):
    def test_difficult_text(self):
        values = ["=1+1", "001", "2026-12-14", "a\nb", "<&\"'>", " spaces ", "café ✅", "_x0041_", "5" * 20, "tab\there"]
        self.assertEqual(xlsx.read(xlsx.write([Sheet("S", [values])])), {"S": [values]})

    def test_characters_that_are_not_allowed_are_removed(self):
        self.assertEqual(xlsx.read(xlsx.write([Sheet("S", [["a\x00b\x1b[0m\r\nc"]])]))["S"], [["ab[0m\nc"]])

    def test_numbers_and_gaps(self):
        self.assertEqual(xlsx.read(xlsx.write([Sheet("S", [[3, "", "x"], [], ["y"]])]))["S"], [["3", "", "x"], [], ["y"]])

    def test_column_letters(self):
        self.assertEqual([xlsx.column(n) for n in (0, 25, 26, 701, 702)], ["A", "Z", "AA", "ZZ", "AAA"])

    def test_long_text_is_cut_at_the_limit(self):
        self.assertEqual(len(xlsx.read(xlsx.write([Sheet("S", [["x" * 40000]])]))["S"][0][0]), 32767)


class OtherAppsTest(unittest.TestCase):
    def test_shared_text_with_formatting(self):
        data = from_another_app(
            '<row r="2"><c r="B2" t="s"><v>0</v></c><c r="D2" t="s"><v>1</v></c></row>',
            shared="<si><r><t>PA</t></r><r><rPr><b/></rPr><t>SS</t></r><rPh><t>ignored</t></rPh></si><si><t>plain</t></si>")
        self.assertEqual(xlsx.read(data), {"One": [[], ["", "PASS", "", "plain"]]})

    def test_dates_numbers_and_formulas(self):
        data = from_another_app(
            '<row r="1"><c r="A1" s="1"><v>46370</v></c><c r="B1" s="2"><v>46370.5</v></c><c r="C1"><v>46370</v></c>'
            '<c r="D1"><v>1.5</v></c><c r="E1" t="str"><f>1&amp;2</f><v>12</v></c></row>',
            styles='<numFmts><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
                   '<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/></cellXfs>')
        self.assertEqual(xlsx.read(data)["One"], [["2026-12-14", "2026-12-14", "46370", "1.5", "12"]])

    def test_cells_without_references(self):
        self.assertEqual(xlsx.read(from_another_app("<row><c><v>1</v></c><c><v>2</v></c></row>"))["One"], [["1", "2"]])


class UnreadableTest(unittest.TestCase):
    def test_clear_error(self):
        for data in (b"", b"not a zip", xlsx.write([Sheet("S", [["x"]])])[:200]):
            self.assertRaises(WorkbookError, xlsx.read, data)

    def test_xml_entities_are_refused(self):
        data = from_another_app('<row/></sheetData></worksheet><!DOCTYPE x [<!ENTITY a "b">]><worksheet><sheetData>')
        self.assertRaises(WorkbookError, xlsx.read, data)


if __name__ == "__main__":
    unittest.main()
