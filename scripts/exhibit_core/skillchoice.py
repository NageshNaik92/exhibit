"""Choose between Exhibit's own guides and a skill from the agent's provider.

Exhibit's guide is the default. Another skill replaces it only if the team or the user names it, or if it's on the tested
list, which holds skills that did at least as well in the benchmark and cost no more. The list starts empty.
"""
import json
import re
from pathlib import Path

from . import config

OWN = "exhibit"
ACTIVITIES = {
    "verify": ("running the app or its tests", "its usual way of running checks"),
    "ui": ("screenshots and UI checks", "references/ui-checks.md"),
    "data": ("data checks", "references/data-checks.md"),
}
TESTED = Path(__file__).resolve().parents[2] / "skills" / "exhibit" / "tested-skills.json"
NAME = re.compile(config.SKILL_NAME)


def rules(root):
    """Return the lines for `exhibit.py start`: none unless there's a skill to consider, so it costs nothing."""
    team = config.load(root).get("skills") or {}
    own, problem = config.local_skills(root)
    tested = _tested()
    lines = ["- exhibit.local.yml has a problem, so it's ignored: %s. Tell the user." % problem] if problem else []
    chosen = []
    for activity, (what, guide) in ACTIVITIES.items():
        name = own.get(activity) or team.get(activity)
        if name == OWN:
            continue
        names = [name] if name else tested.get(activity, [])
        if names:
            chosen.append("- For %s, use %s if it's in your session, instead of %s." % (
                what, " or ".join("the skill `%s`" % n for n in names), guide))
    if chosen:
        chosen.append("- If a skill named here isn't there, fails or leaves a criterion unproved, use Exhibit's own guide for that. "
                      "A skill saying \"verified\" isn't proof: save output or a screenshot as usual.")
    return lines + chosen


def _tested():
    try:
        data = json.loads(TESTED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {key: [n for n in data.get(key) or [] if isinstance(n, str) and NAME.match(n)] for key in ACTIVITIES}
