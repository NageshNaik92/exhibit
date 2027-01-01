import re
import struct
import unittest
import zlib
from xml.etree import ElementTree

from tests.helpers import ROOT  # noqa: F401  (puts scripts/ on the path)

from exhibit_core import diagram, docx
from exhibit_core.diagram import DiagramError
from exhibit_core.markdown import Span, inline, parse, plain_text

W = "{%s}" % docx.WORD


def png(width=4, height=2):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + b"\x40\x80\xc0" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class MarkdownTest(unittest.TestCase):
    def kinds(self, text):
        return [(b.kind, b.level, plain_text(b.spans) or b.text) for b in parse(text)]

    def test_blocks(self):
        self.assertEqual(
            self.kinds("# Title #\n\nTwo\nlines  \nbreak\n\n> [!NOTE]\n> Careful\n\n---\n\n![A b](c.png)\n"),
            [("heading", 1, "Title"), ("paragraph", 0, "Two lines\nbreak"), ("quote", 0, "Note: Careful"),
             ("rule", 0, ""), ("picture", 0, "A b")])

    def test_lists_keep_their_numbers_around_code(self):
        blocks = parse("1. One\n   ```bash\n   a\n     b\n   ```\n2. Two\n   - x\n     more\n   - [x] y\n3. Three\n\nText\n\n5. Five\n")
        self.assertEqual([(b.kind, b.level, b.number) for b in blocks],
                         [("item", 0, 1), ("code", 1, None), ("item", 0, 2), ("item", 1, None), ("item", 1, None),
                          ("item", 0, 3), ("paragraph", 0, None), ("item", 0, 5)])
        self.assertEqual(blocks[1].text, "a\n  b")
        self.assertEqual(plain_text(blocks[3].spans), "x more")
        self.assertEqual(plain_text(blocks[4].spans), "☑ y")
        self.assertEqual(blocks[0].list_id, blocks[5].list_id)
        self.assertNotEqual(blocks[0].list_id, blocks[7].list_id)

    def test_table(self):
        table = parse("| A | B |\n|---|:-:|\n| a \\| b | `c` |\n| short |\n\nAfter")[0]
        self.assertEqual([[plain_text(cell) for cell in row] for row in table.rows], [["A", "B"], ["a | b", "c"], ["short", ""]])

    def test_comments_are_dropped_except_in_code(self):
        blocks = parse("a <!-- x\ny --> b\n\n```\n<!-- kept -->\n```\n")
        self.assertEqual(blocks[1].text, "<!-- kept -->")
        self.assertEqual(blocks[1].line, 4)
        self.assertNotIn("x", plain_text(blocks[0].spans))

    def test_text_styles(self):
        self.assertEqual(inline("a **b `c`** *d* [e *f*](g) h_i_j 2 * 3 * 4 \\*k\\*"), [
            Span("a "), Span("b ", bold=True), Span("c", bold=True, code=True), Span(" "), Span("d", italic=True), Span(" "),
            Span("e ", href="g"), Span("f", italic=True, href="g"), Span(" h_i_j 2 * 3 * 4 "), Span("*"), Span("k"), Span("*")])


class DiagramTest(unittest.TestCase):
    def test_reads_shapes_labels_and_chains(self):
        chart = diagram.parse('flowchart LR\n %% note\n a([User]) -->|asks| b["Web (app)"]; \n b --> c[(Data)] & d{OK?}\n d -- no --> a\n classDef x fill:#fff\n e')
        self.assertEqual({n: (" ".join(node.lines), node.shape) for n, node in chart.nodes.items()}, {
            "a": ("User", "round"), "b": ("Web (app)", "box"), "c": ("Data", "store"), "d": ("OK?", "choice"), "e": ("e", "box")})
        self.assertEqual([(e.start, e.end, e.label) for e in chart.edges],
                         [("a", "b", "asks"), ("b", "c", ""), ("b", "d", ""), ("d", "a", "no")])
        self.assertIn("User → Web (app) (asks)", chart.describe())

    def test_boxes_never_overlap_and_stay_inside(self):
        for text in (
            "flowchart LR\n a-->b-->c-->d\n a-->d\n d-->a\n b-->e\n e-->c\n f-->c\n a-->a",
            "graph TD\n a[One long label that has to wrap]-->b & c & d & e\n b & c & d --> f\n f-->a\n a-->f",
            "flowchart TD\n a---b\n b---a\n c",
        ):
            chart = diagram.parse(text)
            nodes = list(chart.nodes.values())
            for i, one in enumerate(nodes):
                self.assertGreaterEqual(one.x - one.width / 2, 0)
                self.assertLessEqual(one.x + one.width / 2, chart.width)
                self.assertGreaterEqual(one.y - one.height / 2, 0)
                self.assertLessEqual(one.y + one.height / 2, chart.height)
                for two in nodes[i + 1:]:
                    apart = abs(one.x - two.x) >= (one.width + two.width) / 2 or abs(one.y - two.y) >= (one.height + two.height) / 2
                    self.assertTrue(apart, (text, one.name, two.name))
            self.assertTrue(all(len(edge.points) >= 2 for edge in chart.edges))

    def test_what_it_cannot_draw_is_refused(self):
        for text in ("", "sequenceDiagram\n a->>b: hi", "flowchart LR\n subgraph x\n a\n end", "flowchart LR\n a[open", "flowchart LR\n a ~~~ b"):
            self.assertRaises(DiagramError, diagram.parse, text)

    def test_wide_diagram_is_turned_to_fit(self):
        text = "flowchart LR\n" + "\n".join("a%d[Quite a long label] --> a%d" % (i, i + 1) for i in range(6))
        chart, scale = docx.fit(text)
        self.assertFalse(chart.across)
        self.assertGreaterEqual(scale, docx.SMALLEST)


class DocxTest(unittest.TestCase):
    def test_a_file_that_unpacks_too_large_isnt_unpacked(self):
        import io
        import zipfile
        from unittest import mock
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/document.xml", "x" * 5000)
        self.assertIn("word/document.xml", docx.read_parts(data.getvalue()))
        with mock.patch.object(docx, "MAX_UNPACKED", 4000):
            self.assertIsNone(docx.read_parts(data.getvalue()))

    TEXT = ("# Title & more\n\n## One\n\n**b** `c` [l](https://example.com/?a=1&b=2) [s](#two)\n\n1. x\n\n- y\n\n| A |\n|---|\n| a |\n\n"
            "## Two\n\n![What it shows](a.png)\n\n```console\n$ a <b>\n```\n\n### Three\n\n```mermaid\nflowchart LR\n a -->|\"x\"| b[(B & C)]\n```\n")

    def build(self, text=None):
        return docx.build(parse(text or self.TEXT), {"a.png": png(2000, 1000)})

    def test_every_part_is_valid_xml_and_every_relation_exists(self):
        parts = self.build()
        for name, data in parts.items():
            if name.endswith((".xml", ".rels")):
                ElementTree.fromstring(data)
        document = parts["word/document.xml"].decode("utf-8")
        relations = ElementTree.fromstring(parts["word/_rels/document.xml.rels"])
        targets = {r.get("Id"): (r.get("Target"), r.get("TargetMode")) for r in relations}
        used = set(re.findall(r'r:(?:id|embed)="([^"]+)"', document))
        self.assertLessEqual(used, set(targets))
        self.assertTrue(all("word/" + target in parts for target, mode in targets.values() if mode is None))
        anchors = set(re.findall(r'w:anchor="([^"]+)"', document))
        self.assertLessEqual(anchors, set(re.findall(r'<w:bookmarkStart w:id="\d+" w:name="([^"]+)"', document)))
        styles = set(re.findall(r'w:styleId="([^"]+)"', parts["word/styles.xml"].decode("utf-8")))
        self.assertLessEqual(set(re.findall(r'<w:(?:p|r|tbl)Style w:val="([^"]+)"', document)), styles)
        numbers = set(re.findall(r'<w:num w:numId="(\d+)"', parts["word/numbering.xml"].decode("utf-8")))
        self.assertLessEqual(set(re.findall(r'<w:numId w:val="(\d+)"', document)), numbers)
        drawings = re.findall(r'<wp:docPr id="(\d+)"', document)
        self.assertEqual(len(drawings), len(set(drawings)))

    def test_contents_captions_and_text(self):
        body = ElementTree.fromstring(self.build()["word/document.xml"])
        text = ["".join(t.text or "" for t in p.iter(W + "t")) for p in body.iter(W + "p")]
        for wanted in ("Title & more", "Contents", "Figure 1: What it shows", "$ a <b>"):
            self.assertIn(wanted, text)
        self.assertTrue(any("a → B & C (x)" in line for line in text), "a description for apps that can't draw it")

    def test_pictures_fit_the_page_and_keep_their_shape(self):
        for width, height in ((4000, 1000), (100, 4000), (40, 20)):
            document = docx.build(parse("![a](a.png)"), {"a.png": png(width, height)})["word/document.xml"].decode("utf-8")
            x, y = (int(v) / docx.EMU for v in re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', document).groups())
            self.assertLessEqual(x, docx.PAGE_WIDTH + 1)
            self.assertLessEqual(y, docx.PAGE_HEIGHT)
            self.assertAlmostEqual(x / y, width / height, delta=0.05 * width / height)

    def test_table_columns_fit_their_longest_word(self):
        table = "| Setting | What |\n|---|---|\n| `EXHIBIT_BROWSER` | %s |\n" % ("many words " * 30)
        document = docx.build(parse(table), {})["word/document.xml"].decode("utf-8")
        widths = [int(w) / 20 for w in re.findall(r'<w:gridCol w:w="(\d+)"', document)]
        self.assertGreater(widths[0], len("EXHIBIT_BROWSER") * 5)
        self.assertLessEqual(sum(widths), docx.PAGE_WIDTH)

    def test_jpeg_size(self):
        data = b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x0b\x08\x00\x10\x00\x20\x01\x01\x11\x00"
        self.assertEqual(docx.picture_size(data), (32, 16))
        self.assertIsNone(docx.picture_size(b"<svg/>"))

    def test_same_input_same_bytes_and_changes_are_noticed(self):
        parts = self.build()
        self.assertEqual(docx.pack(parts), docx.pack(self.build()))
        self.assertTrue(docx.is_untouched(docx.read_parts(docx.pack(parts))))
        parts["word/document.xml"] = parts["word/document.xml"].replace(b"Title", b"Other")
        self.assertFalse(docx.is_untouched(parts))
        self.assertFalse(docx.is_untouched(docx.read_parts(b"not a zip")))


if __name__ == "__main__":
    unittest.main()
