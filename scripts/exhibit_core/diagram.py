"""Read and lay out simple Mermaid flowcharts: boxes joined by arrows.

GitHub draws the same text in the Markdown file, so one source gives a diagram
in both places. All sizes are in points.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

FONT, LINE, CHARACTER = 9, 12, 5.0  # font size, line height, average width of a character
WRAP = 24
GAP_NODES = 18
SHAPES = (  # longest first
    ("([", "])", "round"), ("[(", ")]", "store"), ("((", "))", "circle"), ("[[", "]]", "box"),
    ("[/", "/]", "box"), ("[", "]", "box"), ("(", ")", "round"), ("{", "}", "choice"),
)
NAME = re.compile(r"[A-Za-z0-9_][\w-]*?(?=\s|$|[\[({&;]|--|==|-\.)")
ARROW = re.compile(r"\s*(?P<line>-\.->|-\.-|==>|===|--+>|---+)\s*(?:\|(?P<label>[^|]*)\|\s*)?")
WORDS_ARROW = re.compile(r"\s*(?:--|==|-\.)\s+(?P<label>[^-=.|>][^|>]*?)\s+(?P<line>\.->|==+>|--+>)\s*")
IGNORED = re.compile(r"^(classDef|class|style|linkStyle|%%)")


class DiagramError(Exception):
    pass


@dataclass
class Node:
    name: str
    lines: List[str]
    shape: str = "box"
    x: float = 0  # centre
    y: float = 0
    width: float = 0
    height: float = 0


@dataclass
class Edge:
    start: str
    end: str
    label: str = ""
    arrow: bool = True
    dashed: bool = False
    points: List[Tuple[float, float]] = field(default_factory=list)


@dataclass
class Diagram:
    across: bool  # left to right, rather than top to bottom
    nodes: Dict[str, Node] = field(default_factory=dict)
    edges: List[Edge] = field(default_factory=list)
    width: float = 0
    height: float = 0

    def describe(self):
        """The same information in words, for screen readers and apps that can't draw it."""
        names = {name: " ".join(node.lines) for name, node in self.nodes.items()}
        lines = ["%s → %s%s" % (names[e.start], names[e.end], " (%s)" % e.label if e.label else "") for e in self.edges]
        joined = {name for e in self.edges for name in (e.start, e.end)}
        return lines + [names[name] for name in self.nodes if name not in joined]


def parse(text, turn=False):
    """Read the diagram and work out where everything goes. turn swaps its direction."""
    lines = [line.strip().rstrip(";") for line in text.splitlines()]
    lines = [line for line in lines if line and not IGNORED.match(line)]
    first = re.fullmatch(r"(?:flowchart|graph)\s+(LR|RL|TD|TB|BT)", lines[0]) if lines else None
    if not first:
        raise DiagramError("it must start with: flowchart LR, or: flowchart TD. For other kinds of diagram, use a picture")
    diagram = Diagram((first.group(1) in ("LR", "RL")) != turn)
    for line in lines[1:]:
        _statement(diagram, line)
    if not diagram.nodes:
        raise DiagramError("it has no boxes")
    if first.group(1) in ("RL", "BT"):
        raise DiagramError("it must run left to right (LR) or top to bottom (TD)")
    _lay_out(diagram)
    return diagram


def _statement(diagram, line):
    starts, rest = _group(diagram, line, line)
    while rest:
        arrow = ARROW.match(rest) or WORDS_ARROW.match(rest)
        if not arrow:
            _stop(line)
        ends, rest = _group(diagram, rest[arrow.end():], line)
        label = " ".join(_lines(arrow.group("label") or ""))
        for start in starts:
            for end in ends:
                diagram.edges.append(Edge(start, end, label, ">" in arrow.group("line"), "." in arrow.group("line")))
        starts = ends


def _group(diagram, text, line):
    """Read one or more boxes joined by &. Return their names and the rest of the line."""
    names = []
    while True:
        text = text.lstrip()
        found = NAME.match(text)
        if not found or found.group() in ("subgraph", "end", "direction", "click"):
            _stop(line)
        name, text = found.group(), text[found.end():]
        node = diagram.nodes.setdefault(name, Node(name, [name]))
        for opening, closing, shape in SHAPES:
            if text.startswith(opening):
                end = text.find('"' + closing, 1) + 1 if text[len(opening):].startswith('"') else text.find(closing)
                if end < 1:
                    _stop(line)
                node.lines, node.shape = _lines(text[len(opening):end]) or [name], shape
                text = text[end + len(closing):]
                break
        names.append(name)
        if not text.lstrip().startswith("&"):
            return names, text.strip()
        text = text.lstrip()[1:]


def _stop(line):
    raise DiagramError('"%s" isn\'t supported. Use boxes and arrows only, such as: A[Web app] -->|reads| B[(Database)]' % line)


def _lines(text):
    """Split a label into lines that fit in a box."""
    lines = []
    for part in re.split(r"<br\s*/?>|\\n", text.strip().strip('"')):
        words, line = part.split(), ""
        for word in words:
            if line and len(line) + 1 + len(word) > WRAP:
                lines.append(line)
                line = word
            else:
                line = (line + " " + word).strip()
        if line:
            lines.append(line)
    return lines


# --- Layout ---------------------------------------------------------------
# Boxes go in ranks, one step apart. An arrow that crosses a rank gets an empty
# place in it, so that it goes around the boxes instead of through them.

def _lay_out(diagram):
    across = diagram.across
    for node in diagram.nodes.values():
        node.width = max(60, max(len(line) for line in node.lines) * CHARACTER + 18)
        node.height = len(node.lines) * LINE + 14
        if node.shape == "choice":
            node.width, node.height = node.width * 1.5, node.height * 1.8
        elif node.shape == "store":
            node.height += 10
        elif node.shape == "circle":
            node.width = node.height = max(node.width, node.height)

    links = _without_loops(diagram)
    rank = _ranks(diagram, links)
    ranks = [[] for _ in range(max(rank.values()) + 1)]
    for name in diagram.nodes:
        ranks[rank[name]].append(name)
    size = {name: (node.height if across else node.width) for name, node in diagram.nodes.items()}

    paths, near = [], []  # near: pairs of neighbours in consecutive ranks
    for number, (start, end, _) in enumerate(links):
        path = [start]
        for level in range(rank[start] + 1, rank[end]):
            place = "%d/%d" % (number, level)
            ranks[level].append(place)
            size[place] = 12
            path.append(place)
        path.append(end)
        paths.append(path)
        near += list(zip(path, path[1:]))
    before, after = {}, {}
    for a, b in near:
        after.setdefault(a, []).append(b)
        before.setdefault(b, []).append(a)
    _order(ranks, before, after)
    place = _places(ranks, size, before, after)

    # Where each rank sits along the direction of the arrows
    labels = [0] * len(ranks)
    for edge, path in zip(diagram.edges, paths):
        if len(path) % 2 == 0:  # otherwise its middle, where the label goes, is beside a box
            level = rank[path[0]] + len(path) // 2 - 1
            labels[level] = max(labels[level], len(edge.label))
    along, position = [], 0.0
    for level, names in enumerate(ranks):
        depth = max([(n.width if across else n.height) for n in (diagram.nodes.get(name) for name in names) if n] or [0])
        along.append((position + depth / 2, depth))
        position += depth + (max(40, labels[level] * CHARACTER + 40 if labels[level] else 0) if across else 36)

    for name, node in diagram.nodes.items():
        main = along[rank[name]][0]
        node.x, node.y = (main, place[name]) if across else (place[name], main)
    for edge, path, (start, end, turned) in zip(diagram.edges, paths, links):
        shift = _shift(diagram, edge)
        points = [_side(diagram.nodes[start], across, 1, shift)]
        for name in path[1:-1]:
            level = int(name.split("/")[1])
            points += [_point(along[level][0] + side * along[level][1] / 2, place[name], across) for side in (-1, 1)]
        points.append(_side(diagram.nodes[end], across, -1, shift))
        edge.points = points[::-1] if turned else points
        if start == end:
            node = diagram.nodes[start]
            right, top = node.x + node.width / 2, node.y - node.height / 2
            edge.points = [(right - 10, top), (right - 10, top - 12), (right + 12, top - 12), (right + 12, node.y), (right, node.y)]
    _move_to_origin(diagram)


def _without_loops(diagram):
    """Return (start, end, turned) for each edge, turning the ones that close a loop."""
    state, turned = {}, set()
    following = {}
    for number, edge in enumerate(diagram.edges):
        following.setdefault(edge.start, []).append((number, edge.end))

    for root in diagram.nodes:
        stack = [(root, iter(following.get(root, [])))] if root not in state else []
        if stack:
            state[root] = "open"
        while stack:
            name, rest = stack[-1]
            number, end = next(rest, (None, None))
            if number is None:
                state[name] = "done"
                stack.pop()
            elif state.get(end) == "open":
                turned.add(number)
            elif end not in state:
                state[end] = "open"
                stack.append((end, iter(following.get(end, []))))
    return [(e.end, e.start, True) if n in turned else (e.start, e.end, False) for n, e in enumerate(diagram.edges)]


def _ranks(diagram, links):
    rank = dict.fromkeys(diagram.nodes, 0)
    for _ in diagram.nodes:
        for start, end, _ in links:
            if start != end:
                rank[end] = max(rank[end], rank[start] + 1)
    return rank


def _order(ranks, before, after):
    """Reorder each rank to reduce crossings, by the average place of its neighbours."""
    for turn in range(8):
        down = turn % 2 == 0
        levels = range(1, len(ranks)) if down else range(len(ranks) - 2, -1, -1)
        for level in levels:
            other = {name: i for i, name in enumerate(ranks[level - 1 if down else level + 1])}
            links = before if down else after
            current = {name: i for i, name in enumerate(ranks[level])}

            def average(name):
                found = [other[n] for n in links.get(name, []) if n in other]
                return sum(found) / len(found) if found else current[name]
            ranks[level].sort(key=average)


def _places(ranks, size, before, after):
    """Place each rank's boxes side by side, as close as possible to their neighbours."""
    place = {}
    for names in ranks:
        position = 0.0
        for name in names:
            place[name] = position + size[name] / 2
            position += size[name] + GAP_NODES
        for name in names:
            place[name] -= (position - GAP_NODES) / 2
    for turn in range(12):
        for names in (ranks if turn % 2 == 0 else ranks[::-1]):
            wanted = []
            for name in names:
                near = [place[n] for n in before.get(name, []) + after.get(name, [])]
                wanted.append(sum(near) / len(near) if near else place[name])
            left, right = [], [0.0] * len(names)
            for i, name in enumerate(names):
                least = left[-1] + (size[names[i - 1]] + size[name]) / 2 + GAP_NODES if i else wanted[0]
                left.append(max(wanted[i], least))
            for i in range(len(names) - 1, -1, -1):
                most = right[i + 1] - (size[names[i + 1]] + size[names[i]]) / 2 - GAP_NODES if i + 1 < len(names) else wanted[i]
                right[i] = min(wanted[i], most)
            for i, name in enumerate(names):
                place[name] = (left[i] + right[i]) / 2
    return place


def _point(main, other, across):
    return (main, other) if across else (other, main)


def _side(node, across, side, shift):
    if node.shape == "choice":
        shift = 0  # only its corners touch the sides
    return (node.x + side * node.width / 2, node.y + shift) if across else (node.x + shift, node.y + side * node.height / 2)


def _shift(diagram, edge):
    """Keep arrows between the same two boxes apart."""
    same = [e for e in diagram.edges if {e.start, e.end} == {edge.start, edge.end}]
    place = next(i for i, e in enumerate(same) if e is edge)
    return (place - (len(same) - 1) / 2) * 14


def label_box(edge):
    """Return (x, y, width, height) for an edge's label, centred on its middle segment."""
    middle = (len(edge.points) - 1) // 2
    (x1, y1), (x2, y2) = edge.points[middle], edge.points[middle + 1]
    width = len(edge.label) * CHARACTER + 10
    return (x1 + x2) / 2 - width / 2, (y1 + y2) / 2 - LINE / 2 - 1, width, LINE + 2


def _move_to_origin(diagram):
    boxes = [(n.x - n.width / 2, n.y - n.height / 2, n.x + n.width / 2, n.y + n.height / 2) for n in diagram.nodes.values()]
    for edge in diagram.edges:
        boxes += [(x, y, x, y) for x, y in edge.points]
        if edge.label:
            x, y, width, height = label_box(edge)
            boxes.append((x, y, x + width, y + height))
    left, top = min(b[0] for b in boxes) - 2, min(b[1] for b in boxes) - 2
    for node in diagram.nodes.values():
        node.x, node.y = node.x - left, node.y - top
    for edge in diagram.edges:
        edge.points = [(x - left, y - top) for x, y in edge.points]
    diagram.width = max(b[2] for b in boxes) - left + 2
    diagram.height = max(b[3] for b in boxes) - top + 2
