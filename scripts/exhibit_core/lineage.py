"""What depends on a dbt model, read from the manifest dbt writes, so criteria can cover what must not break.

Nothing is guessed and nothing is kept: the graph is dbt's own `child_map`, read when a task starts. Without a
manifest, or without a model named in the task title, there's nothing to say.
"""
import json
import re
from pathlib import Path

MANIFEST = "target/manifest.json"
SHOWN = 20
MAX_BYTES = 200 * 1024 * 1024


def downstream_note(root, title):
    """Return lines naming the models downstream of each model in the title, or [] if there's nothing to say."""
    root = Path(root)
    path = root / MANIFEST
    if not (root / "dbt_project.yml").is_file() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        return []
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        nodes, children = manifest["nodes"], manifest["child_map"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(nodes, dict) or not isinstance(children, dict):
        return []
    by_name = {node.get("name"): key for key, node in nodes.items()
               if isinstance(node, dict) and node.get("resource_type") in ("model", "seed", "snapshot")}
    words = set(re.findall(r"[A-Za-z_][\w]*", title))
    lines = []
    for name in sorted(words & set(by_name)):
        below = _below(by_name[name], children, nodes)
        if not below:
            lines.append("- %s: nothing in the project depends on it." % name)
            continue
        shown = ", ".join(below[:SHOWN]) + (" and %d more" % (len(below) - SHOWN) if len(below) > SHOWN else "")
        lines.append("- %s: %s" % (name, shown))
    if not lines:
        return []
    note = ["Downstream, from %s (dbt's lineage; cover what must not break):" % MANIFEST] + lines
    newest = max((p.stat().st_mtime for p in (root / "models").rglob("*.sql")), default=0) if (root / "models").is_dir() else 0
    if newest > path.stat().st_mtime:
        note.append("Some models changed after the manifest was written: run `dbt parse` and start again to be sure.")
    return note


def _below(start, children, nodes):
    """Every model, snapshot and exposure below start, nearest first. Tests are left out: they're checks, not things."""
    seen, order, queue = {start}, [], [start]
    while queue:
        for child in children.get(queue.pop(0)) or []:
            if child in seen or not isinstance(child, str):
                continue
            seen.add(child)
            kind = child.split(".")[0]
            if kind in ("model", "snapshot", "exposure", "metric", "semantic_model"):
                node = nodes.get(child) or {}
                order.append("%s%s" % (node.get("name") or child.split(".")[-1], "" if kind == "model" else " (%s)" % kind))
                queue.append(child)
    return order
