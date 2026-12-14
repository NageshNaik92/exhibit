"""Write and read simple Excel workbooks, using only zipfile and XML.

No spreadsheet app is needed. The files follow the Office Open XML standard, so
Excel, LibreOffice, Numbers and Google Sheets can open them.
"""
import datetime
import io
import re
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple
from xml.etree import ElementTree
from xml.sax.saxutils import escape, quoteattr

MAX_CELL = 32767  # Excel's limit
MAX_FILE = 100 * 1024 * 1024
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
NS, REL = "{%s}" % MAIN, "{%s}" % OFFICE
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
NOT_ALLOWED = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")

# name: (font, fill, border, wrap text). The numbers point into _styles_xml().
STYLES = {
    "text": (0, 0, 1, True),
    "plain": (0, 0, 0, False),
    "title": (1, 0, 0, False),
    "heading": (2, 0, 0, False),
    "label": (2, 0, 1, True),
    "header": (3, 2, 1, True),
    "input": (0, 3, 1, True),
    "input_header": (3, 4, 1, True),
}
STYLE_IDS = {name: number for number, name in enumerate(STYLES, 1)}


class WorkbookError(Exception):
    pass


@dataclass
class Sheet:
    name: str
    rows: List[Sequence] = field(default_factory=list)  # a cell is a value or a (value, style) pair
    widths: Sequence[int] = ()
    header_row: int = 0  # 1-based; gets a filter and stays visible when scrolling
    choices: Dict[int, Sequence[str]] = field(default_factory=dict)  # column index: allowed values
    colours: Sequence[Tuple[str, str]] = ()  # (value, "good", "bad" or "waiting")
    hidden: bool = False


def clean(value):
    """Return the text as a workbook will store it."""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return NOT_ALLOWED.sub("", text)[:MAX_CELL]


def column(index):
    """Return the letters for a 0-based column index."""
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


# --- Writing --------------------------------------------------------------

def write(sheets):
    """Return the workbook as bytes. The same sheets always give the same bytes."""
    parts = {
        "[Content_Types].xml": _content_types(len(sheets)),
        "_rels/.rels": _relationships([("officeDocument", "xl/workbook.xml")]),
        "xl/workbook.xml": _workbook_xml(sheets),
        "xl/_rels/workbook.xml.rels": _relationships(
            [("worksheet", "worksheets/sheet%d.xml" % n) for n in range(1, len(sheets) + 1)] + [("styles", "styles.xml")]
        ),
        "xl/styles.xml": _styles_xml(),
    }
    for number, sheet in enumerate(sheets, 1):
        parts["xl/worksheets/sheet%d.xml" % number] = _sheet_xml(sheet)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0  # otherwise it depends on the operating system
            archive.writestr(info, (XML + text).encode("utf-8"))
    return out.getvalue()


def _content_types(count):
    prefix = "application/vnd.openxmlformats-"
    parts = [("/xl/workbook.xml", "sheet.main"), ("/xl/styles.xml", "styles")]
    parts += [("/xl/worksheets/sheet%d.xml" % n, "worksheet") for n in range(1, count + 1)]
    return (
        '<Types xmlns="%s/content-types">' % PACKAGE
        + '<Default Extension="rels" ContentType="%spackage.relationships+xml"/>' % prefix
        + '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join('<Override PartName="%s" ContentType="%sofficedocument.spreadsheetml.%s+xml"/>' % (name, prefix, kind)
                  for name, kind in parts)
        + "</Types>"
    )


def _relationships(targets):
    return '<Relationships xmlns="%s/relationships">%s</Relationships>' % (PACKAGE, "".join(
        '<Relationship Id="rId%d" Type="%s/%s" Target="%s"/>' % (n, OFFICE, kind, target)
        for n, (kind, target) in enumerate(targets, 1)
    ))


def _workbook_xml(sheets):
    names = "".join(
        '<definedName name="_xlnm._FilterDatabase" localSheetId="%d" hidden="1">%s</definedName>'
        % (index, escape("'%s'!%s" % (sheet.name, _table_range(sheet, "$%s$%d"))))
        for index, sheet in enumerate(sheets) if sheet.header_row
    )
    return (
        '<workbook xmlns="%s" xmlns:r="%s"><bookViews><workbookView/></bookViews><sheets>' % (MAIN, OFFICE)
        + "".join(
            '<sheet name=%s sheetId="%d"%s r:id="rId%d"/>' % (quoteattr(sheet.name), n, ' state="veryHidden"' if sheet.hidden else "", n)
            for n, sheet in enumerate(sheets, 1)
        )
        + "</sheets>" + ("<definedNames>%s</definedNames>" % names if names else "") + "</workbook>"
    )


def _table_range(sheet, form="%s%d"):
    last = column(len(sheet.rows[sheet.header_row - 1]) - 1)
    return form % ("A", sheet.header_row) + ":" + form % (last, len(sheet.rows))


def _sheet_xml(sheet):
    out = ['<worksheet xmlns="%s"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>' % MAIN]
    out.append('<sheetViews><sheetView showGridLines="0" workbookViewId="0">')
    if sheet.header_row:
        below = "A%d" % (sheet.header_row + 1)
        out.append('<pane ySplit="%d" topLeftCell="%s" activePane="bottomLeft" state="frozen"/>' % (sheet.header_row, below))
        out.append('<selection pane="bottomLeft" activeCell="%s" sqref="%s"/>' % (below, below))
    out.append('</sheetView></sheetViews><sheetFormatPr defaultRowHeight="15"/>')
    if sheet.widths:
        out.append("<cols>%s</cols>" % "".join(
            '<col min="%d" max="%d" width="%d" style="%d" customWidth="1"/>' % (n, n, width, STYLE_IDS["plain"])
            for n, width in enumerate(sheet.widths, 1)
        ))
    out.append("<sheetData>")
    for number, row in enumerate(sheet.rows, 1):
        out.append('<row r="%d">' % number)
        for index, cell in enumerate(row):
            value, style = cell if isinstance(cell, tuple) else (cell, "header" if number == sheet.header_row else "text")
            out.append(_cell_xml(column(index) + str(number), value, STYLE_IDS[style]))
        out.append("</row>")
    out.append("</sheetData>")
    if sheet.header_row:
        out.append('<autoFilter ref="%s"/>' % _table_range(sheet))
    if sheet.colours:
        out.append(_colours_xml(sheet))
    if sheet.choices:
        out.append(_choices_xml(sheet))
    out.append('<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/>')
    out.append('<pageSetup orientation="landscape" fitToHeight="0"/></worksheet>')
    return "".join(out)


def _cell_xml(ref, value, style):
    if isinstance(value, int):
        return '<c r="%s" s="%d"><v>%d</v></c>' % (ref, style, value)
    if value in (None, ""):
        return '<c r="%s" s="%d"/>' % (ref, style)
    # _x0041_ means a character code in this format, so escape text that looks like one.
    text = escape(re.sub(r"_(?=x[0-9A-Fa-f]{4}_)", "_x005F_", clean(value)))
    # Stored as text, so a value that starts with = is never run as a formula.
    return '<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, style, text)


def _colours_xml(sheet):
    formats = {"good": 0, "bad": 1, "waiting": 2}
    area = "A1:%s%d" % (column(max(len(row) for row in sheet.rows) - 1), len(sheet.rows))
    rules = "".join(
        '<cfRule type="cellIs" dxfId="%d" priority="%d" operator="equal"><formula>"%s"</formula></cfRule>'
        % (formats[colour], priority, escape(value))
        for priority, (value, colour) in enumerate(sheet.colours, 1)
    )
    return '<conditionalFormatting sqref="%s">%s</conditionalFormatting>' % (area, rules)


def _choices_xml(sheet):
    # Empty rows below the table get the drop-downs too, for rows that people add.
    first, last = sheet.header_row + 1, len(sheet.rows) + 200
    rules = "".join(
        '<dataValidation type="list" allowBlank="1" showErrorMessage="1" errorTitle="Not allowed" error=%s sqref="%s%d:%s%d">'
        '<formula1>"%s"</formula1></dataValidation>'
        % (quoteattr("Use one of: " + ", ".join(options)), column(index), first, column(index), last, escape(",".join(options)))
        for index, options in sorted(sheet.choices.items())
    )
    return '<dataValidations count="%d">%s</dataValidations>' % (len(sheet.choices), rules)


def _styles_xml():
    def font(bold=False, size=10, colour="222222"):
        return '<font>%s<sz val="%d"/><color rgb="FF%s"/><name val="Calibri"/><family val="2"/></font>' % ("<b/>" if bold else "", size, colour)

    def fill(colour):
        return '<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/><bgColor indexed="64"/></patternFill></fill>' % colour

    edges = "".join('<%s style="thin"><color rgb="FFD0D5DD"/></%s>' % (side, side) for side in ("left", "right", "top", "bottom"))
    cells = "".join(
        # 49 is the text format. It stops dates and IDs being turned into numbers.
        '<xf numFmtId="49" fontId="%d" fillId="%d" borderId="%d" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1"'
        ' applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"%s/></xf>'
        % (font_id, fill_id, border_id, ' wrapText="1"' if wrap else "")
        for font_id, fill_id, border_id, wrap in STYLES.values()
    )
    highlights = "".join(
        '<dxf><font><b/><color rgb="FF%s"/></font><fill><patternFill patternType="solid"><fgColor rgb="FF%s"/>'
        '<bgColor rgb="FF%s"/></patternFill></fill></dxf>' % (text, back, back)
        for text, back in (("006100", "C6EFCE"), ("9C0006", "FFC7CE"), ("7F6000", "FFEB9C"))
    )
    return (
        '<styleSheet xmlns="%s">' % MAIN
        + '<fonts count="4">%s%s%s%s</fonts>' % (font(), font(True, 16), font(True, 11), font(True, 10, "FFFFFF"))
        + '<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        + fill("1F3864") + fill("FFF8DC") + fill("8A6D00") + "</fills>"
        + '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border>%s<diagonal/></border></borders>' % edges
        + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        + '<cellXfs count="%d"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>%s</cellXfs>' % (len(STYLES) + 1, cells)
        + '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        + '<dxfs count="3">%s</dxfs></styleSheet>' % highlights
    )


# --- Reading --------------------------------------------------------------

def read(data):
    """Return {sheet name: rows}, with every cell as text. Dates become YYYY-MM-DD."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_FILE:
                raise WorkbookError("the workbook is too large")
            names = set(archive.namelist())
            links = {link.get("Id"): link.get("Target") for link in _parse(archive, "xl/_rels/workbook.xml.rels")}
            shared, dates = [], set()
            if "xl/sharedStrings.xml" in names:
                shared = [_text(item) for item in _parse(archive, "xl/sharedStrings.xml")]
            if "xl/styles.xml" in names:
                dates = _date_styles(_parse(archive, "xl/styles.xml"))
            sheets = {}
            for sheet in _parse(archive, "xl/workbook.xml").iter(NS + "sheet"):
                target = links[sheet.get(REL + "id")]
                path = target.lstrip("/") if target.startswith("/") else "xl/" + target
                if path in names:
                    sheets[sheet.get("name")] = _rows(_parse(archive, path), shared, dates)
            return sheets
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, IndexError, RuntimeError, OverflowError) as error:
        raise WorkbookError("the workbook can't be read: %s" % error)


def _parse(archive, name):
    data = archive.read(name)
    if b"<!DOCTYPE" in data:  # spreadsheet apps never write one, and it can be used in attacks
        raise WorkbookError("the workbook contains unexpected XML")
    return ElementTree.fromstring(data)


def _text(node):
    # Phonetic guides (rPh) also hold text, but they aren't part of the value.
    parts = [node.findtext(NS + "t") or ""] + [run.findtext(NS + "t") or "" for run in node.findall(NS + "r")]
    return clean(re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m.group(1), 16)), "".join(parts)))


def _date_styles(styles):
    codes = {int(item.get("numFmtId")): item.get("formatCode", "") for item in styles.iter(NS + "numFmt")}
    found, cells = set(), styles.find(NS + "cellXfs")
    for index, cell in enumerate(cells if cells is not None else []):
        number = int(cell.get("numFmtId", 0))
        code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", codes.get(number, ""))
        if 14 <= number <= 22 or re.search("[ymdYMD]", code):
            found.add(index)
    return found


def _rows(sheet, shared, dates):
    rows = []
    for row in sheet.iter(NS + "row"):
        number = int(row.get("r") or len(rows) + 1)
        while len(rows) < number:
            rows.append([])
        cells = rows[number - 1]
        for cell in row.findall(NS + "c"):
            index = len(cells)
            letters = re.match("[A-Z]+", cell.get("r") or "")
            if letters:
                index = 0
                for letter in letters.group():
                    index = index * 26 + ord(letter) - 64
                index -= 1
            cells.extend([""] * (index + 1 - len(cells)))
            cells[index] = _value(cell, shared, dates)
    return rows


def _value(cell, shared, dates):
    kind = cell.get("t", "n")
    if kind == "inlineStr":
        inline = cell.find(NS + "is")
        return _text(inline) if inline is not None else ""
    raw = cell.findtext(NS + "v") or ""
    if kind == "s" and raw:
        return shared[int(raw)]
    if kind == "n" and raw:
        number = float(raw)
        if int(cell.get("s", 0)) in dates:
            return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(number))).isoformat()
        return str(int(number)) if number == int(number) else raw
    return clean(raw)
