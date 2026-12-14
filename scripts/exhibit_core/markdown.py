"""Read the part of Markdown that the project documents use."""
import re
from dataclasses import dataclass, field
from typing import List, NamedTuple, Optional

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,4}[.)])\s+(.*)$")
PICTURE = re.compile(r"^!\[([^\]]*)\]\(\s*<?([^)>]+?)>?\s*\)$")
RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
TABLE_LINE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
INLINE = re.compile(
    r"\\(?P<escaped>[\\`*_{}\[\]()#+.!|<>~-])"
    r"|(?P<ticks>`+)(?P<code>.+?)(?<!`)(?P=ticks)(?!`)"
    r"|\[(?P<label>(?:[^\[\]]|\[[^\]]*\])+)\]\(\s*<?(?P<href>[^)\s>]+)>?\s*\)"
    r"|<(?P<auto>https?://[^>\s]+)>"
    r"|(?P<br><br\s*/?>)"
    r"|\*\*(?P<bold>.+?)\*\*(?!\*)"
    r"|(?<![\w*])\*(?P<italic>[^\s*](?:[^*]*[^\s*])?)\*(?![\w*])"
    r"|(?<![\w_])_(?P<italic2>[^\s_](?:[^_]*[^\s_])?)_(?![\w_])"
)


class Span(NamedTuple):
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    href: str = ""


@dataclass
class Block:
    kind: str  # heading, paragraph, item, code, table, picture, quote or rule
    line: int
    spans: List[Span] = field(default_factory=list)
    level: int = 0  # of a heading or a list item; also how far a block is indented inside a list
    text: str = ""  # of code; the caption of a picture
    info: str = ""  # after the opening ``` of code; the path of a picture
    number: Optional[int] = None  # of an item in a numbered list
    list_id: int = 0
    rows: List[List[List[Span]]] = field(default_factory=list)  # of a table, headings first
    end: int = 0  # the last line of code, without the closing ```


def inline(text, bold=False, italic=False, href=""):
    """Split text into spans with the same formatting."""
    spans, position = [], 0

    def plain(part):
        if part:
            spans.append(Span(part, bold, italic, False, href))

    for match in INLINE.finditer(text):
        plain(text[position:match.start()])
        position = match.end()
        found = match.groupdict()
        if found["escaped"]:
            plain(found["escaped"])
        elif found["code"]:
            spans.append(Span(found["code"].strip() or found["code"], bold, italic, True, href))
        elif found["label"]:
            spans += inline(found["label"], bold, italic, found["href"])
        elif found["auto"]:
            spans.append(Span(found["auto"], bold, italic, False, found["auto"]))
        elif found["br"]:
            plain("\n")
        elif found["bold"]:
            spans += inline(found["bold"], True, italic, href)
        else:
            spans += inline(found["italic"] or found["italic2"], bold, True, href)
    plain(text[position:])
    return spans


def plain_text(spans):
    return "".join(span.text for span in spans)


def parse(text):
    """Return the document as a list of blocks."""
    text = _blank_comments(text.replace("\r\n", "\n"))
    return _Parser(text.split("\n")).blocks


def _blank_comments(text):
    """Remove <!-- comments --> outside code, and keep the line numbers."""
    parts = re.split(r"(^[ \t]*(?:```|~~~).*?^[ \t]*(?:```|~~~)[ \t]*$)", text, flags=re.M | re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), parts[i], flags=re.S)
    return "".join(parts)


class _Parser:
    def __init__(self, lines):
        self.lines, self.blocks, self.row = lines, [], 0
        self.lists = []  # the open lists: (indent of the marker, numbered, list id)
        self.list_count = 0
        while self.row < len(lines):
            self._block()

    def _block(self):
        line = self.lines[self.row]
        number, indent = self.row + 1, len(line) - len(line.lstrip())
        if not line.strip():
            self.row += 1
            return
        item, fence = LIST_ITEM.match(line), FENCE.match(line)
        if not item or RULE.match(line):
            while self.lists and indent <= self.lists[-1][0]:
                self.lists.pop()  # text at this depth ends the list
        level = len(self.lists)
        if fence:
            self._code(fence, number, level)
        elif RULE.match(line):
            self.blocks.append(Block("rule", number))
            self.row += 1
        elif HEADING.match(line):
            marks, words = HEADING.match(line).groups()
            self.blocks.append(Block("heading", number, inline(words), len(marks)))
            self.row += 1
        elif item:
            self._item(item, number)
        elif "|" in line and self.row + 1 < len(self.lines) and "-" in self.lines[self.row + 1] \
                and TABLE_LINE.match(self.lines[self.row + 1]):
            self._table(number)
        elif line.lstrip().startswith(">"):
            self._quote(number, level)
        elif PICTURE.match(line.strip()):
            caption, path = PICTURE.match(line.strip()).groups()
            self.blocks.append(Block("picture", number, level=level, text=caption.strip(), info=path))
            self.row += 1
        else:
            self.blocks.append(Block("paragraph", number, inline(self._words()), level))

    def _code(self, fence, number, level):
        indent, marks, info = len(fence.group(1)), fence.group(2), fence.group(3).strip()
        found = []
        self.row += 1
        while self.row < len(self.lines):
            line = self.lines[self.row]
            if line.strip().startswith(marks) and not line.strip().strip(marks[0]):
                break
            found.append(line[min(indent, len(line) - len(line.lstrip())):])
            self.row += 1
        self.blocks.append(Block("code", number, level=level, text="\n".join(found), info=info, end=self.row))
        self.row += 1

    def _item(self, item, number):
        indent, marker, _ = len(item.group(1)), item.group(2), item.group(3)
        numbered = marker[0].isdigit()
        while self.lists and indent < self.lists[-1][0]:
            self.lists.pop()
        if self.lists and indent < self.lists[-1][0] + 2 and self.lists[-1][1] != numbered:
            self.lists.pop()  # the same depth, but another kind of list
        if not self.lists or indent >= self.lists[-1][0] + 2:
            self.list_count += 1
            self.lists.append((indent, numbered, self.list_count))
        self.lines[self.row] = item.group(3)
        words = self._words()
        for box, symbol in (("[ ] ", "☐ "), ("[x] ", "☑ "), ("[X] ", "☑ ")):
            if words.startswith(box):
                words = symbol + words[4:]
        self.blocks.append(Block("item", number, inline(words), len(self.lists) - 1,
                                 number=int(marker[:-1]) if numbered else None, list_id=self.lists[-1][2]))

    def _words(self):
        """Join the lines of a paragraph. Two spaces at the end of a line keep the line break."""
        words = ""
        while self.row < len(self.lines):
            line = self.lines[self.row]
            if words and (not line.strip() or FENCE.match(line) or HEADING.match(line) or LIST_ITEM.match(line)
                          or line.lstrip().startswith(">") or PICTURE.match(line.strip()) or RULE.match(line)):
                break
            words += line.strip() + ("<br>" if line.endswith("  ") else " ")
            self.row += 1
        return re.sub(r"(<br>|\s)+$", "", words)

    def _quote(self, number, level):
        words = []
        while self.row < len(self.lines) and self.lines[self.row].lstrip().startswith(">"):
            words.append(self.lines[self.row].lstrip()[1:].strip())
            self.row += 1
        text = re.sub(r"^\[!(\w+)\]\s*", lambda m: "**%s:** " % m.group(1).capitalize(), " ".join(words))
        for part in re.split(r"\s{2,}", text):
            if part:
                self.blocks.append(Block("quote", number, inline(part), level))

    def _table(self, number):
        rows = []
        while self.row < len(self.lines) and "|" in self.lines[self.row]:
            rows.append([inline(cell) for cell in _cells(self.lines[self.row])])
            self.row += 1
            if len(rows) == 1:
                self.row += 1  # the line under the headings
        width = len(rows[0])
        rows = [row[:width] + [[] for _ in range(width - len(row))] for row in rows]
        self.blocks.append(Block("table", number, rows=rows))


def _cells(line):
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]
