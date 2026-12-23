import json
import re
import shutil
import struct
import subprocess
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
        found = {p.relative_to(ROOT).as_posix() for p in list(ROOT.glob(".*-plugin/plugin.json"))
                 + list(ROOT.glob("directory-edition/.*-plugin/plugin.json"))}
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
            # The directory edition holds instructions only, so it describes itself differently.
            for field in ("name", "license", "repository") + (() if name.startswith("directory-edition/") else ("description",)):
                self.assertEqual(load(name)[field], load(MANIFESTS[0])[field], name)

    def test_every_marketplace_offers_exhibit(self):
        for name in MARKETPLACES:
            marketplace = load(name)
            self.assertEqual(marketplace["name"], "nageshnaik92", name)
            self.assertEqual([p["name"] for p in marketplace["plugins"]], ["exhibit"], name)


class ReleaseTest(unittest.TestCase):
    """What people and installers expect to find in the plugin."""

    def shipped(self):
        names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=str(ROOT), stdout=subprocess.PIPE).stdout
        return [ROOT / name for name in names.decode("utf-8").split("\0") if name and (ROOT / name).is_file()]

    def test_icon_is_a_large_square_png(self):
        data = (ROOT / load(".claude-plugin/plugin.json")["icon"]).read_bytes()
        self.assertEqual((data[:8], data[12:16], data[-8:-4]), (b"\x89PNG\r\n\x1a\n", b"IHDR", b"IEND"))
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual(width, height)
        self.assertTrue(512 <= width <= 2048 and len(data) < 2000000)

    def test_readme_answers_the_usual_questions(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for heading in ("Install", "Try it", "Privacy", "If something goes wrong"):
            self.assertIn("\n## %s\n" % heading, text)
        self.assertGreaterEqual(len(re.findall(r'(?m)^\| "[^|]+" \|', text.split("## Try it")[1].split("\n## ")[0])), 3)

    def test_files_are_small_and_hold_no_credentials(self):
        files = self.shipped()
        self.assertLess(len(files), 500)
        secret = re.compile(rb"ghp_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|sk-ant-[a-z0-9]|-----BEGIN [A-Z ]*PRIVATE KEY")
        for path in files:
            data = path.read_bytes()
            self.assertLess(len(data), 250000, path)
            self.assertIsNone(secret.search(data), path)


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


class TestHelpersTest(unittest.TestCase):
    def test_no_helper_hides_a_method_of_unittest(self):
        """A helper called fail once made every failed assertion in its class pass, since assertEqual calls self.fail."""
        own = {name for name in dir(unittest.TestCase) if not name.startswith("__")}
        own -= {"setUp", "tearDown", "setUpClass", "tearDownClass"}
        found = ["%s: %s" % (path.name, name) for path in sorted((ROOT / "tests").glob("test_*.py"))
                 for name in re.findall(r"(?m)^    def (\w+)\(", path.read_text(encoding="utf-8")) if name in own]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
