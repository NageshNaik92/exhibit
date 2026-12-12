import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from exhibit_core import __version__  # noqa: E402


def load_manifest(name):
    return json.loads((ROOT / ".claude-plugin" / name).read_text(encoding="utf-8"))


class CliTest(unittest.TestCase):
    def test_version_exits_zero_and_prints_version(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "exhibit.py"), "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "exhibit " + __version__)


class ManifestTest(unittest.TestCase):
    def test_plugin_manifest_has_required_keys(self):
        plugin = load_manifest("plugin.json")
        for key in ("name", "version", "description", "author", "license"):
            self.assertTrue(plugin.get(key), key)
        self.assertEqual(plugin["name"], "exhibit")
        self.assertTrue(plugin["author"].get("name"))

    def test_marketplace_manifest_lists_the_plugin(self):
        marketplace = load_manifest("marketplace.json")
        for key in ("name", "owner", "plugins"):
            self.assertTrue(marketplace.get(key), key)
        self.assertTrue(marketplace["owner"].get("name"))
        # The entry name must match plugin.json or installing by name fails.
        entries = {p["name"]: p["source"] for p in marketplace["plugins"]}
        self.assertEqual(entries, {load_manifest("plugin.json")["name"]: "./"})


if __name__ == "__main__":
    unittest.main()
