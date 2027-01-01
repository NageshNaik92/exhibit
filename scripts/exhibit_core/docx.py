"""Write Word documents from Markdown, using only zipfile and XML.

No Word is needed. The files follow the Office Open XML standard, so Word,
LibreOffice, Pages and Google Docs can open them.
"""
import hashlib
import io
import re
import struct
import zipfile
from xml.sax.saxutils import escape, quoteattr

from . import diagram
from .markdown import plain_text

LAYOUT = "1"  # raise this when the design changes, so that documents get rebuilt
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
DRAWING = "http://schemas.openxmlformats.org/drawingml/2006"
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MICROSOFT = "http://schemas.microsoft.com/office/word/2010/"
NAMES = ('xmlns:w="%s" xmlns:r="%s/relationships" xmlns:wp="%s/wordprocessingDrawing" xmlns:a="%s/main" xmlns:pic="%s/picture"'
         ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
         ' xmlns:wpg="%swordprocessingGroup" xmlns:wps="%swordprocessingShape"'
         % (WORD, OFFICE, DRAWING, DRAWING, DRAWING, MICROSOFT, MICROSOFT))
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
STAMP = "docProps/custom.xml"
PAGE_WIDTH, PAGE_HEIGHT = 468, 600  # the space for text, in points
EMU = 12700  # in a point
NOT_ALLOWED = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")
MAX_UNPACKED = 100 * 1024 * 1024
SMALLEST = 0.75  # a diagram shrunk further than this can't be read


def read_parts(data):
    """Return {name: content} of a .docx, or None if it isn't one."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED:
                return None  # too large to be one Exhibit wrote; unpacking it could fill the memory
            return {item.filename: archive.read(item.filename) for item in archive.infolist()}
    except (zipfile.BadZipFile, RuntimeError, OSError, ValueError):
        return None


def is_untouched(parts):
    """Return True if nothing has changed the file since Exhibit built it."""
    stamp = re.search(rb"<vt:lpwstr>([0-9a-f]{64})</vt:lpwstr>", (parts or {}).get(STAMP, b""))
    return bool(stamp) and stamp.group(1).decode("ascii") == _hash(parts)


def _hash(parts):
    digest = hashlib.sha256()
    for name in sorted(parts):
        if name != STAMP:
            digest.update(("%s:%d:" % (name, len(parts[name]))).encode("utf-8") + parts[name])
    return digest.hexdigest()


def fit(text):
    """Return (diagram, scale). A diagram that's too wide for the page is turned to run downwards."""
    best = (None, 0)
    for turn in (False, True):
        chart = diagram.parse(text, turn)
        scale = min(1, PAGE_WIDTH / chart.width, PAGE_HEIGHT / chart.height)
        if scale > best[1]:
            best = (chart, scale)
        if best[1] >= SMALLEST:
            break
    return best


def picture_size(data):
    """Return (width, height) in pixels of a PNG or JPEG, or None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        position = 2
        while position + 9 < len(data) and data[position] == 0xFF:
            marker = data[position + 1]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[position + 5:position + 9])
                return width, height
            position += 2 + struct.unpack(">H", data[position + 2:position + 4])[0]
    return None


def build(blocks, pictures):
    """Return the parts of the document. The same input always gives the same parts.

    pictures is {path: content} for every picture in the blocks.
    """
    return _Document(blocks, pictures).parts


def pack(parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0  # otherwise it depends on the operating system
            archive.writestr(info, data)
    return out.getvalue()


def _leads_on(block):
    """Keep "For example:" on the same page as what follows it."""
    return "<w:keepNext/>" if plain_text(block.spans).endswith(":") else ""


class _Document:
    def __init__(self, blocks, pictures):
        self.pictures, self.media, self.links, self.numbers = pictures, {}, {}, {}
        self.drawings = self.figures = 0
        self.headings = [(i, b) for i, b in enumerate(blocks) if b.kind == "heading"]
        title = next((plain_text(b.spans) for _, b in self.headings if b.level == 1), "Document")
        self.body = []
        contents_done = False
        for index, block in enumerate(blocks):
            if block.kind == "heading" and block.level == 2 and not contents_done:
                self._contents()
                contents_done = True
            getattr(self, "_" + block.kind)(block, index)
        self.parts = {name: (XML + text).encode("utf-8") for name, text in self._texts(title).items()}
        for path, name in self.media.items():
            self.parts["word/media/" + name] = pictures[path]
        self.parts[STAMP] = (
            XML + '<Properties xmlns="%s/custom-properties" xmlns:vt="%s/docPropsVTypes">'
            '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="ExhibitBuild"><vt:lpwstr>%s</vt:lpwstr>'
            "</property></Properties>" % (OFFICE, OFFICE, _hash(self.parts))).encode("ascii")

    # --- Blocks -----------------------------------------------------------

    def _add(self, content, style=None, extra=""):
        properties = ('<w:pStyle w:val="%s"/>' % style if style else "") + extra
        self.body.append("<w:p>%s%s</w:p>" % ("<w:pPr>%s</w:pPr>" % properties if properties else "", content))

    def _contents(self):
        """List the sections. Word's own contents table would ask to be updated when the file opens."""
        listed = [(i, b) for i, b in self.headings if b.level in (2, 3)]
        if len(listed) < 3:
            return
        self._add(_run("Contents"), "ContentsTitle")
        for index, block in listed:
            self._add('<w:hyperlink w:anchor="section%d" w:history="1">%s</w:hyperlink>'
                      % (index, _run(plain_text(block.spans))), "Contents%d" % (block.level - 1))

    def _heading(self, block, index):
        style = "Title" if block.level == 1 else "Heading%d" % min(block.level - 1, 4)
        self._add('<w:bookmarkStart w:id="%d" w:name="section%d"/>%s<w:bookmarkEnd w:id="%d"/>'
                  % (index, index, self._runs(block.spans), index), style)

    def _paragraph(self, block, index):
        self._add(self._runs(block.spans), extra=_leads_on(block) + _indent(block.level))

    def _quote(self, block, index):
        self._add(self._runs(block.spans), "Quote")

    def _rule(self, block, index):
        self._add("", extra='<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="BFC5D2"/></w:pBdr>')

    def _item(self, block, index):
        number = 1  # the bulleted list
        if block.number is not None:
            number = self.numbers.setdefault(block.list_id, (len(self.numbers) + 2, block.level, block.number))[0]
        self._add(self._runs(block.spans), "ListParagraph",
                  _leads_on(block) + '<w:numPr><w:ilvl w:val="%d"/><w:numId w:val="%d"/></w:numPr>' % (min(block.level, 8), number))

    def _code(self, block, index):
        if block.info.split(" ")[0] == "mermaid":
            return self._diagram(block)
        lines = block.text.split("\n")
        for i, line in enumerate(lines):
            # Keep short blocks on one page, and leave no gap between the lines.
            keep = "<w:keepNext/>" if i + 1 < len(lines) and len(lines) <= 25 else ""
            space = '<w:spacing w:before="%d" w:after="%d"/>' % (80 if i == 0 else 0, 160 if i + 1 == len(lines) else 0)
            self._add(_run(line), "Code", keep + space + _indent(block.level))

    def _table(self, block, index):
        longest = [max(min(max([len(word) for word in plain_text(row[c]).split()] or [1]), 30) for row in block.rows)
                   for c in range(len(block.rows[0]))]
        wanted = [max(min(max(len(plain_text(row[c])) for row in block.rows), 60), longest[c], 4) + 2 for c in range(len(longest))]
        # Give each column room for its longest word, then share the rest by how much text there is.
        least = [(length * 5.5 + 12) * 20 for length in longest]
        spare = max(PAGE_WIDTH * 20 - sum(least), 0)
        widths = [low + spare * w / sum(wanted) for low, w in zip(least, wanted)]
        widths = [int(w * PAGE_WIDTH * 20 / sum(widths)) for w in widths]
        out = ['<w:tbl><w:tblPr><w:tblStyle w:val="Grid"/><w:tblW w:w="%d" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
               '<w:tblLook w:val="0020" w:firstRow="1"/></w:tblPr>' % sum(widths)]
        out.append("<w:tblGrid>%s</w:tblGrid>" % "".join('<w:gridCol w:w="%d"/>' % w for w in widths))
        for r, row in enumerate(block.rows):
            out.append("<w:tr><w:trPr><w:cantSplit/>%s</w:trPr>" % ("<w:tblHeader/>" if r == 0 else ""))
            for width, cell in zip(widths, row):
                shade = '<w:shd w:val="clear" w:color="auto" w:fill="1F3864"/>' if r == 0 else ""
                out.append('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s</w:tcPr><w:p><w:pPr><w:pStyle w:val="%s"/></w:pPr>%s</w:p></w:tc>'
                           % (width, shade, "TableHeading" if r == 0 else "TableText", self._runs(cell, plain=r == 0)))
            out.append("</w:tr>")
        self.body.append("".join(out) + "</w:tbl>")
        self._add("", "AfterTable")

    def _picture(self, block, index):
        data = self.pictures[block.info]
        width, height = picture_size(data)
        # 96 pixels an inch is how big it looked on screen. Never stretch it, and keep it within the page.
        points = min(width * 0.75, PAGE_WIDTH)
        points = min(points, PAGE_HEIGHT * 0.75 * width / height)
        size = (int(points * EMU), int(points * EMU * height / width))
        if block.info not in self.media:
            self.media[block.info] = "picture%d%s" % (len(self.media) + 1, ".png" if data[:1] == b"\x89" else ".jpg")
        name = self.media[block.info]
        self.drawings += 1
        self._add(
            '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/>'
            '<wp:docPr id="%d" name="%s" descr=%s/><a:graphic><a:graphicData uri="%s/picture"><pic:pic>'
            '<pic:nvPicPr><pic:cNvPr id="%d" name="%s"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            '<a:ln w="9525"><a:solidFill><a:srgbClr val="BFC5D2"/></a:solidFill></a:ln></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            "</wp:inline></w:drawing></w:r>"
            % (size + (self.drawings, name, quoteattr(_clean(block.text)), DRAWING, self.drawings, name,
                       self._relation("image", "media/" + name)) + size), "Figure", "<w:keepNext/>")
        self._caption(block.text)

    def _caption(self, text):
        self.figures += 1
        self._add(_run("Figure %d: %s" % (self.figures, text)), "Caption")

    def _diagram(self, block):
        chart, scale = fit(block.text)
        words = chart.describe()
        self.drawings += 1
        size = (int(chart.width * scale * EMU), int(chart.height * scale * EMU))
        shapes = "".join(_shapes(chart, scale))
        drawing = (
            '<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/>'
            '<wp:docPr id="%d" name="Diagram %d" descr=%s/><wp:cNvGraphicFramePr/>'
            '<a:graphic><a:graphicData uri="%swordprocessingGroup"><wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm>'
            '<a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/><a:chOff x="0" y="0"/><a:chExt cx="%d" cy="%d"/></a:xfrm></wpg:grpSpPr>'
            "%s</wpg:wgp></a:graphicData></a:graphic></wp:inline></w:drawing>"
            % (size + (self.drawings, self.drawings, quoteattr(_clean("; ".join(words))), MICROSOFT) + size + size + (shapes,)))
        fallback = "<w:br/>".join("<w:t>%s</w:t>" % escape(_clean(line)) for line in words)
        self._add('<w:r><mc:AlternateContent><mc:Choice Requires="wpg">%s</mc:Choice><mc:Fallback>%s</mc:Fallback>'
                  "</mc:AlternateContent></w:r>" % (drawing, fallback), "Figure")

    # --- Text -------------------------------------------------------------

    def _runs(self, spans, plain=False):
        out = []
        for span in spans:
            style = ""
            if span.code:
                style += '<w:rStyle w:val="CodeText"/>' if not plain else ""
            elif span.href:
                style += '<w:rStyle w:val="Hyperlink"/>'
            style += ("<w:b/>" if span.bold else "") + ("<w:i/>" if span.italic else "")
            run = _run(span.text, style)
            if span.href.startswith("#"):
                target = self._anchor(span.href[1:])
                run = '<w:hyperlink w:anchor="%s" w:history="1">%s</w:hyperlink>' % (target, run) if target else run
            elif span.href:
                run = '<w:hyperlink r:id="%s" w:history="1">%s</w:hyperlink>' % (self._relation("hyperlink", span.href), run)
            out.append(run)
        return "".join(out)

    def _anchor(self, name):
        for index, block in self.headings:
            if anchor(plain_text(block.spans)) == name.lower():
                return "section%d" % index
        return None

    def _relation(self, kind, target):
        return self.links.setdefault((kind, target), "rId%d" % (len(self.links) + 10))

    # --- The other files in the document ----------------------------------

    def _texts(self, title):
        word = "application/vnd.openxmlformats-officedocument.wordprocessingml."
        parts = [("document", "document.main"), ("styles", "styles"), ("numbering", "numbering"), ("settings", "settings"), ("footer1", "footer")]
        types = (
            '<Types xmlns="%s/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="jpg" ContentType="image/jpeg"/>' % PACKAGE
            + "".join('<Override PartName="/word/%s.xml" ContentType="%s%s+xml"/>' % (name, word, kind) for name, kind in parts)
            + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            + '<Override PartName="/%s" ContentType="application/vnd.openxmlformats-officedocument.custom-properties+xml"/></Types>' % STAMP)
        relation = '<Relationship Id="%s" Type="%s" Target=%s%s/>'
        kinds = OFFICE + "/relationships/"
        main = [relation % ("rId%d" % n, kinds + kind, '"%s"' % target, "") for n, (kind, target) in enumerate(
            (("styles", "styles.xml"), ("numbering", "numbering.xml"), ("settings", "settings.xml"), ("footer", "footer1.xml")), 1)]
        main += [relation % (key, kinds + kind, quoteattr(target), ' TargetMode="External"' if kind == "hyperlink" else "")
                 for (kind, target), key in self.links.items()]
        relationships = '<Relationships xmlns="%s/relationships">%%s</Relationships>' % PACKAGE
        return {
            "[Content_Types].xml": types,
            "_rels/.rels": relationships % "".join((
                relation % ("rId1", kinds + "officeDocument", '"word/document.xml"', ""),
                relation % ("rId2", PACKAGE + "/relationships/metadata/core-properties", '"docProps/core.xml"', ""),
                relation % ("rId3", kinds + "custom-properties", '"%s"' % STAMP, ""))),
            "docProps/core.xml": '<cp:coreProperties xmlns:cp="%s/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
                                 "<dc:title>%s</dc:title><dc:creator>Exhibit</dc:creator></cp:coreProperties>" % (PACKAGE, escape(_clean(title))),
            "word/document.xml": '<w:document %s><w:body>%s<w:sectPr><w:footerReference w:type="default" r:id="rId4"/>'
                                 '<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1300" w:right="1440" w:bottom="1300" w:left="1440"'
                                 ' w:header="700" w:footer="600" w:gutter="0"/></w:sectPr></w:body></w:document>' % (NAMES, "".join(self.body)),
            "word/_rels/document.xml.rels": relationships % "".join(main),
            "word/styles.xml": _styles(),
            "word/numbering.xml": _numbering(self.numbers.values()),
            "word/settings.xml": '<w:settings xmlns:w="%s"><w:defaultTabStop w:val="720"/><w:compat><w:compatSetting w:name="compatibilityMode"'
                                 ' w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>' % WORD,
            "word/footer1.xml": '<w:ftr %s><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr>%s<w:r><w:tab/></w:r><w:r><w:t xml:space="preserve">Page </w:t></w:r>'
                                '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>'
                                % (NAMES, _run("%s · built by Exhibit from text, so edit the .md file instead" % title)),
        }


def anchor(text):
    """The name GitHub gives to a heading, for links such as #how-it-works."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def _clean(text):
    return NOT_ALLOWED.sub("", text)


def _run(text, style=""):
    parts = []
    for i, line in enumerate(_clean(text).split("\n")):
        line = escape(line).replace("\t", '</w:t><w:tab/><w:t xml:space="preserve">')
        parts.append(("<w:br/>" if i else "") + '<w:t xml:space="preserve">%s</w:t>' % line)
    return "<w:r>%s%s</w:r>" % ("<w:rPr>%s</w:rPr>" % style if style else "", "".join(parts))


def _indent(level):
    return '<w:ind w:left="%d"/>' % (360 * level) if level else ""


def _shapes(chart, scale):
    """Yield the shapes of a diagram: arrows first, so that the boxes and labels cover their ends."""
    number, font = 1, max(int(round(diagram.FONT * scale * 2)), 10)

    def emu(value):
        return int(value * scale * EMU)

    def shape(x, y, width, height, kind, fill, line, text="", flip="", bold=False):
        nonlocal number
        number += 1
        words = ""
        if text:
            words = "<wps:txbx><w:txbxContent>%s</w:txbxContent></wps:txbx>" % "".join(
                '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>'
                '<w:r><w:rPr>%s<w:color w:val="1B2433"/><w:sz w:val="%d"/></w:rPr><w:t>%s</w:t></w:r></w:p>'
                % ("<w:b/>" if bold else "", font, escape(_clean(part))) for part in text)
        return (
            '<wps:wsp><wps:cNvPr id="%d" name="Shape %d"/>%s<wps:spPr><a:xfrm%s><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="%s"><a:avLst/></a:prstGeom>%s%s</wps:spPr>%s'
            '<wps:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"><a:noAutofit/></wps:bodyPr></wps:wsp>'
            % (number, number, "<wps:cNvCnPr/>" if kind == "line" else "<wps:cNvSpPr/>", flip, emu(x), emu(y), emu(width), emu(height),
               kind, fill, line, words))

    plain = '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
    for edge in chart.edges:
        for i, ((x1, y1), (x2, y2)) in enumerate(zip(edge.points, edge.points[1:])):
            last = i + 2 == len(edge.points)
            flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
            line = '<a:ln w="12700">%s%s%s</a:ln>' % (
                plain % "5B6577", '<a:prstDash val="dash"/>' if edge.dashed else "",
                '<a:tailEnd type="triangle" w="med" len="med"/>' if last and edge.arrow else "")
            yield shape(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1), "line", "<a:noFill/>", line, flip=flip)
    kinds = {"box": "rect", "round": "roundRect", "store": "can", "choice": "diamond", "circle": "ellipse"}
    for node in chart.nodes.values():
        yield shape(node.x - node.width / 2, node.y - node.height / 2, node.width, node.height, kinds[node.shape],
                    plain % ("FFF4D6" if node.shape == "choice" else "E4F2EA" if node.shape == "store" else "E8EDF7"),
                    '<a:ln w="12700">%s</a:ln>' % (plain % "1F3864"), node.lines, bold=True)
    for edge in chart.edges:
        if edge.label:
            yield shape(*diagram.label_box(edge), "rect", plain % "FFFFFF", "<a:ln><a:noFill/></a:ln>", [edge.label])


def _styles():
    def style(name, title, paragraph="", text="", based="Normal", kind="paragraph", after=""):
        return '<w:style w:type="%s" w:styleId="%s"%s><w:name w:val="%s"/>%s%s<w:qFormat/>%s%s</w:style>' % (
            kind, name, ' w:default="1"' if name == "Normal" else "", title,
            '<w:basedOn w:val="%s"/>' % based if based and name != "Normal" else "", after,
            "<w:pPr>%s</w:pPr>" % paragraph if paragraph else "", "<w:rPr>%s</w:rPr>" % text if text else "")

    def look(size, colour="1B2433", bold=False):
        return ("<w:b/>" if bold else "") + '<w:color w:val="%s"/><w:sz w:val="%d"/>' % (colour, size * 2)

    def spacing(before, after, more=""):
        return more + '<w:spacing w:before="%d" w:after="%d"/>' % (before * 20, after * 20)

    mono = '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
    following = '<w:next w:val="Normal"/>'
    headings = "".join(
        style("Heading%d" % n, "heading %d" % n, spacing(before, 4, "<w:keepNext/><w:keepLines/>") + '<w:outlineLvl w:val="%d"/>' % (n - 1),
              look(size, "1F3864", True), after=following)
        for n, size, before in ((1, 16, 18), (2, 13, 14), (3, 11, 10), (4, 11, 8)))
    border = "".join('<w:%s w:val="single" w:sz="4" w:space="0" w:color="BFC5D2"/>' % side
                     for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    return (
        '<w:styles xmlns:w="%s"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/>'
        '<w:sz w:val="21"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr>'
        "</w:pPrDefault></w:docDefaults>" % WORD
        + style("Normal", "Normal")
        + style("Title", "Title", spacing(0, 10), look(24, "1F3864", True), after=following) + headings
        + style("ContentsTitle", "Contents Title", spacing(6, 4), look(12, "1F3864", True))
        + style("Contents1", "Contents 1", spacing(0, 2), look(10.5, "2F5496"))
        + style("Contents2", "Contents 2", spacing(0, 2) + '<w:ind w:left="360"/>', look(10, "2F5496"))
        + style("ListParagraph", "List Paragraph", spacing(0, 3))
        + style("Quote", "Quote", '<w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="8EA3CC"/></w:pBdr>' + spacing(4, 8) + '<w:ind w:left="240"/>')
        + style("Code", "Code", '<w:keepLines/><w:shd w:val="clear" w:color="auto" w:fill="F3F5F9"/>', mono + '<w:sz w:val="17"/>')
        + style("Figure", "Figure", spacing(6, 4) + '<w:jc w:val="center"/>')
        + style("Caption", "caption", spacing(0, 12) + '<w:jc w:val="center"/>', "<w:i/>" + look(9.5, "5B6577"))
        + style("TableText", "Table Text", spacing(2, 2), '<w:sz w:val="19"/>')
        + style("TableHeading", "Table Heading", spacing(2, 2, "<w:keepNext/>"), look(9.5, "FFFFFF", True))
        + style("AfterTable", "After Table", spacing(0, 4), '<w:sz w:val="8"/>')
        + style("Footer", "footer", '<w:tabs><w:tab w:val="right" w:pos="9360"/></w:tabs>', look(8.5, "7A8394"))
        + '<w:style w:type="character" w:styleId="CodeText"><w:name w:val="Code Text"/><w:rPr>%s<w:sz w:val="19"/>'
          '<w:shd w:val="clear" w:color="auto" w:fill="F3F5F9"/></w:rPr></w:style>' % mono
        + '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr><w:color w:val="2F5496"/><w:u w:val="single"/></w:rPr></w:style>'
        + '<w:style w:type="table" w:styleId="Grid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>%s</w:tblBorders><w:tblCellMar>'
          '<w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style></w:styles>' % border)


def _numbering(lists):
    def levels(numbered):
        out = []
        for level in range(9):
            mark = ("decimal", "%%%d." % (level + 1)) if numbered else ("bullet", "•–"[level % 2])
            out.append('<w:lvl w:ilvl="%d"><w:start w:val="1"/><w:numFmt w:val="%s"/><w:lvlText w:val="%s"/><w:lvlJc w:val="left"/>'
                       '<w:pPr><w:ind w:left="%d" w:hanging="360"/></w:pPr></w:lvl>' % ((level,) + mark + (360 * (level + 1),)))
        return "".join(out)

    return (
        '<w:numbering xmlns:w="%s"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>%s</w:abstractNum>'
        '<w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/>%s</w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>' % (WORD, levels(False), levels(True))
        + "".join('<w:num w:numId="%d"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="%d"><w:startOverride w:val="%d"/></w:lvlOverride></w:num>'
                  % (number, level, start) for number, level, start in lists)
        + "</w:numbering>")
