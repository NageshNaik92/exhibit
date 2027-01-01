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
from set_version import CHANGELOG, MANIFESTS, release_notes, set_version  # noqa: E402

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


class WorkflowTest(unittest.TestCase):
    """Actions are pinned to a commit, so a moved tag can't change what runs with the repo's token."""

    def workflows(self):
        return sorted((ROOT / ".github" / "workflows").glob("*.yml"))

    def test_every_action_is_pinned_to_a_commit_with_its_tag_noted(self):
        for path in self.workflows():
            for line in path.read_text(encoding="utf-8").splitlines():
                if "uses:" in line:
                    with self.subTest(workflow=path.name, line=line.strip()):
                        self.assertRegex(line, r"uses: [\w.-]+/[\w.-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")

    def test_checkout_doesnt_keep_the_token(self):
        for path in self.workflows():
            text = path.read_text(encoding="utf-8")
            with self.subTest(workflow=path.name):
                self.assertEqual(text.count("actions/checkout@"), text.count("persist-credentials: false"))

    def test_every_npm_package_is_pinned_to_a_version(self):
        installs = []
        for path in self.workflows():
            for line in path.read_text(encoding="utf-8").splitlines():
                if "npm install" in line:
                    packages = [word for word in line.split("npm install", 1)[1].split()
                                if not word.startswith(("-", '"', "$"))]
                    installs.append(path.name)
                    with self.subTest(workflow=path.name, line=line.strip()):
                        self.assertTrue(packages)
                        for package in packages:
                            self.assertRegex(package, r"^(@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+$")
        self.assertEqual(sorted(installs), ["ci.yml", "evals.yml"])

    def test_dependabot_keeps_the_pins_current(self):
        text = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        self.assertIn("package-ecosystem: github-actions", text)

    def test_the_version_is_1_1_0_everywhere(self):
        self.assertEqual({load(name)["version"] for name in MANIFESTS}, {"1.1.0"})
        self.assertEqual(len(MANIFESTS), 3)
        self.assertIn("## [1.1.0] - ", (ROOT / CHANGELOG).read_text(encoding="utf-8"))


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

    def test_a_new_version_dates_the_unreleased_notes(self):
        for end in ("\n", "\r\n"):
            with self.subTest(line_ending=repr(end)):
                text = end.join(["# Changelog", "", "## [Unreleased]", "", "### Added", "- x", "", "## [1.0.0] - 2026-12-22", ""])
                (self.root / CHANGELOG).write_bytes(text.encode("utf-8"))
                set_version(self.root, "1.1.0", today="2027-01-02")
                notes = (self.root / CHANGELOG).read_bytes().decode("utf-8")
                self.assertIn(end.join(["## [Unreleased]", "", "## [1.1.0] - 2027-01-02", "", "### Added", "- x"]), notes)
                self.assertEqual(notes.count("\r\n"), notes.count("\n") if end == "\r\n" else 0, "the file's own line endings")
                set_version(self.root, "1.1.0", today="2027-02-01")
                self.assertEqual((self.root / CHANGELOG).read_bytes().decode("utf-8"), notes, "a version is dated once")

    def test_copying_the_version_leaves_the_changelog_alone(self):
        text = "# Changelog\n\n## [Unreleased]\n\n- x\n"
        (self.root / CHANGELOG).write_text(text, encoding="utf-8")
        set_version(self.root)
        self.assertEqual((self.root / CHANGELOG).read_text(encoding="utf-8"), text)
        self.assertEqual(release_notes("no section here\n", "1.1.0", "2027-01-02"), "no section here\n")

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
