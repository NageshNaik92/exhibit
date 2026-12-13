import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from exhibit_core import __version__  # noqa: E402
from set_version import MANIFESTS, set_version  # noqa: E402

MARKETPLACES = (
    ".claude-plugin/marketplace.json",
    ".cursor-plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
)


def load(name, root=ROOT):
    return json.loads((root / name).read_text(encoding="utf-8"))


class ManifestTest(unittest.TestCase):
    def test_every_plugin_manifest_is_listed(self):
        found = {p.relative_to(ROOT).as_posix() for p in ROOT.glob(".*-plugin/plugin.json")}
        self.assertEqual(found, set(MANIFESTS), "update MANIFESTS in scripts/set_version.py")

    def test_every_plugin_has_the_same_version(self):
        self.assertRegex(__version__, r"\A\d+\.\d+\.\d+\Z")
        for name in MANIFESTS:
            self.assertEqual(
                load(name).get("version"), __version__,
                name + " is out of step: run python scripts/set_version.py",
            )

    def test_plugin_manifests_agree(self):
        for name in MANIFESTS:
            for field in ("name", "description", "license", "repository"):
                self.assertEqual(load(name)[field], load(MANIFESTS[0])[field], name)

    def test_every_marketplace_offers_exhibit(self):
        for name in MARKETPLACES:
            marketplace = load(name)
            self.assertEqual(marketplace["name"], "nageshnaik92", name)
            self.assertEqual([p["name"] for p in marketplace["plugins"]], ["exhibit"], name)


class SetVersionTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.root))
        for name in MANIFESTS:
            (self.root / name).parent.mkdir(parents=True)
            shutil.copy(str(ROOT / name), str(self.root / name))

    def versions(self):
        return {load(name, self.root)["version"] for name in MANIFESTS}

    def test_sets_every_manifest(self):
        set_version(self.root, "9.8.7")
        self.assertEqual(self.versions(), {"9.8.7"})

    def test_without_a_number_copies_the_claude_version(self):
        path = self.root / MANIFESTS[0]
        text = path.read_text(encoding="utf-8").replace(__version__, "9.9.9")
        path.write_text(text, encoding="utf-8")
        set_version(self.root)
        self.assertEqual(self.versions(), {"9.9.9"})

    def test_rejects_anything_but_plain_numbers(self):
        for version in ("0.1.2-alpha.1", "v0.1.2", "0.1"):
            with self.assertRaises(ValueError):
                set_version(self.root, version)
        self.assertEqual(self.versions(), {__version__})


if __name__ == "__main__":
    unittest.main()
