"""AGENTS.md: the facts it's written from, the check that finds what's gone stale, and the command's rules."""
import json
import re
import sys
import unittest

from tests.helpers import ROOT, cli, git, temp_dir, temp_repo, write

from exhibit_core import agents

GOOD = """# AGENTS.md

A shop's orders, as a web app.

## Setup

```bash
pnpm install
```

## Commands

```bash
pnpm run test
pnpm run lint
```

Build with `pnpm run build`. The code is in `src/app/`.

## Definition of done

Work that changes files isn't done until it's proved.
"""


def npm_project(test):
    root = temp_dir(test)
    write(root / "package.json", json.dumps({"scripts": {"test": "vitest", "lint": "eslint .", "build": "vite build"}}))
    write(root / "pnpm-lock.yaml", "lockfileVersion: 9\n")
    write(root / "src" / "app" / "main.ts", "export {}\n")
    return root


def kinds(found):
    return {c["command"]: c["kind"] for c in found["commands"]}


class FactsTest(unittest.TestCase):
    def test_npm_scripts_with_the_projects_package_manager(self):
        found = agents.facts(npm_project(self))
        self.assertEqual(kinds(found), {"pnpm install": "setup", "pnpm run test": "test", "pnpm run lint": "lint",
                                        "pnpm run build": "build"})
        self.assertEqual(found["languages"], [("TypeScript", 1)])
        self.assertEqual(found["folders"], ["src"])

    def test_names_that_read_like_instructions_are_left_out(self):
        # A script name with spaces, or words such as these, isn't a command: Exhibit leaves it out and treats it as data.
        root = temp_dir(self)
        write(root / "package.json", json.dumps({"scripts": {"test": "jest", "lint then deploy everything": "x",
                                                             "system-prompt": "y"}}))
        found = agents.facts(root)
        self.assertEqual(kinds(found), {"npm install": "setup", "npm run test": "test"})
        self.assertEqual(len(found["left_out"]), 2)
        self.assertIn("Left out, because they read like instructions to an agent", agents.render_facts(found))

    def test_python(self):
        root = temp_dir(self)
        write(root / "pyproject.toml", "[project]\nname = 'x'\n\n[tool.pytest.ini_options]\naddopts = '-q'\n\n[tool.ruff]\n")
        write(root / "requirements.txt", "requests\n")
        write(root / "tests" / "test_x.py", "def test_x(): pass\n")
        write(root / "app" / "x.py", "")
        self.assertEqual(kinds(agents.facts(root)), {"pip install -r requirements.txt": "setup",
                                                     "python -m pytest": "test", "ruff check .": "lint"})

    def test_python_without_pytest_uses_unittest(self):
        root = temp_dir(self)
        write(root / "tests" / "test_x.py", "import unittest\n")
        self.assertEqual(kinds(agents.facts(root)), {"python -m unittest discover -s tests": "test"})

    def test_dbt_and_its_rules(self):
        root = temp_dir(self)
        write(root / "dbt_project.yml", "name: shop\n")
        write(root / "models" / "fct_orders.sql", "select 1\n")
        write(root / "exhibit.yml", "data:\n  keys:\n    fct_orders: order_id\n  reconcile:\n    - model: fct_orders\n"
                                    "      against: stg_orders\n      key: order_id\n      tolerance: 0\n")
        found = agents.facts(root)
        self.assertEqual(kinds(found), {"dbt build": "build", "dbt test": "test"})
        text = agents.render_facts(found)
        self.assertIn("fct_orders is keyed on order_id; fct_orders reconciles with stg_orders on order_id", text)
        self.assertIn("SQL (1 file)", text)

    def test_make_targets_without_special_ones(self):
        root = temp_dir(self)
        write(root / "Makefile", ".PHONY: test lint\nCC := gcc\ntest: build\n\tpytest\nlint:\n\truff .\n"
                                 "build docs: deps\n\techo\n%.o: %.c\n\tcc\n")
        self.assertEqual(agents.make_targets(root), ["test", "lint", "build", "docs"])
        self.assertEqual(kinds(agents.facts(root))["make test"], "test")

    def test_instruction_files_and_the_import(self):
        root = temp_dir(self)
        write(root / "AGENTS.md", GOOD)
        write(root / "CLAUDE.md", "Mention `@AGENTS.md` in code doesn't count.\n```\n@AGENTS.md\n```\n")
        self.assertEqual(agents.instructions(root), {"AGENTS.md": True, "CLAUDE.md": True, "CLAUDE.local.md": False,
                                                     "CLAUDE.md imports AGENTS.md": False})
        write(root / "CLAUDE.md", "@AGENTS.md\n\n## Claude Code\n")
        self.assertTrue(agents.instructions(root)["CLAUDE.md imports AGENTS.md"])

    def test_git_ignored_files_and_tool_folders_are_left_out(self):
        root = temp_repo(self)
        write(root / "ignored.txt", "x")
        write(root / "node_modules" / "lib" / "x.js", "")
        write(root / "src" / "a.py", "")
        files = agents.project_files(root)
        self.assertIn("src/a.py", files)
        self.assertNotIn("ignored.txt", files)
        self.assertFalse(any(f.startswith("node_modules/") for f in files))


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.root = npm_project(self)

    def findings(self, text, problems_only=True):
        write(self.root / "AGENTS.md", text)
        return [(f.line, f.message) for f in agents.check(self.root) if f.problem or not problems_only]

    def test_a_correct_file_has_no_problems(self):
        self.assertEqual(self.findings(GOOD), [])

    def test_a_removed_script_is_named_with_its_line(self):
        write(self.root / "package.json", json.dumps({"scripts": {"test": "vitest", "build": "vite build"}}))
        self.assertEqual(self.findings(GOOD), [(15, "The script `lint` isn't in package.json any more.")])

    def test_a_moved_folder(self):
        (self.root / "src" / "app" / "main.ts").rename(self.root / "src" / "main.ts")
        (self.root / "src" / "app").rmdir()
        self.assertEqual(self.findings(GOOD), [(18, "`src/app/` doesn't exist.")])

    def test_a_missing_make_target_and_path_in_a_command(self):
        write(self.root / "Makefile", "test:\n\tpytest\n")
        found = self.findings(GOOD + "\n```\nmake test docs\npython scripts/seed.py --fast\n```\n")
        self.assertIn((25, "The make target `docs` isn't in the Makefile any more."), found)
        self.assertIn((26, "`scripts/seed.py` doesn't exist."), found)

    def test_no_definition_of_done_too_long_and_a_secret(self):
        text = GOOD.replace("## Definition of done", "## Notes") + "API_KEY=abcd1234efgh\n" + "x\n" * 140
        found = self.findings(text)
        self.assertIn((0, "It has 163 lines. Keep it under 150: agents follow a short file better."), found)
        self.assertTrue(any(line == 0 and "no definition of done" in message for line, message in found))
        self.assertIn((23, "This looks like a secret. Remove it, and change it if it was real."), found)

    def test_notes_dont_fail_the_check(self):
        write(self.root / "CLAUDE.md", "# Claude\n")
        notes = self.findings(GOOD + "\n```bash\nno-such-program-xyz --go\n```\n", problems_only=False)
        self.assertIn((0, "CLAUDE.md doesn't import this file, so Claude Code reads only CLAUDE.md here. "
                          "Add a line @AGENTS.md to CLAUDE.md."), notes)
        self.assertTrue(any("`no-such-program-xyz` isn't found" in m for _, m in notes))
        self.assertEqual(self.findings(GOOD + "\n```bash\nno-such-program-xyz --go\n```\n"), [])

    def test_claude_local_md_also_needs_the_import(self):
        write(self.root / "CLAUDE.local.md", "# Mine\n")
        notes = self.findings(GOOD, problems_only=False)
        self.assertIn((0, "CLAUDE.local.md doesn't import this file, so Claude Code reads only CLAUDE.local.md here. "
                          "Add a line @AGENTS.md to CLAUDE.local.md."), notes)
        write(self.root / "CLAUDE.local.md", "@AGENTS.md\n")
        self.assertFalse(any("import" in m for _, m in self.findings(GOOD, problems_only=False)))

    def test_placeholders_trees_and_other_languages_are_left_alone(self):
        extra = ("\nWrite to `.evidence/<task>/` and `docs/testing/`? Not here: `<folder>/x.py`, `$HOME/bin`.\n"
                 "```\nsrc/\n├── app/\n└── gone/\n```\n```yaml\nscript: npm run nothing\n```\n"
                 "See https://example.com/a/b and `owner/repo@v1`.\n")
        found = self.findings(GOOD + extra)
        self.assertEqual(found, [(24, "`docs/testing/` doesn't exist.")])

    def test_package_manager_commands_arent_scripts(self):
        self.assertEqual(self.findings(GOOD + "\n```\nnpm install\nyarn add left-pad\nnpm test\n```\n"), [])


class CommandLineTest(unittest.TestCase):
    def test_facts_and_check(self):
        root = npm_project(self)
        facts = cli(root, "agents", "facts", "--json")
        self.assertEqual(facts.returncode, 0, facts.stderr)
        self.assertIn("pnpm run test", [c["command"] for c in json.loads(facts.stdout)["commands"]])
        missing = cli(root, "agents", "check")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("There's no AGENTS.md", missing.stderr)
        write(root / "AGENTS.md", GOOD)
        self.assertEqual(cli(root, "agents", "check").returncode, 0)
        write(root / "AGENTS.md", GOOD.replace("src/app/", "src/old/"))
        failed = cli(root, "agents", "check")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("Problem: AGENTS.md, line 18: `src/old/` doesn't exist.", failed.stdout)


class CommandTextTest(unittest.TestCase):
    """The slash command and the guide must ask before writing, and never run on their own."""

    def setUp(self):
        self.command = (ROOT / "commands" / "agents.md").read_text(encoding="utf-8")
        self.guide = (ROOT / "skills" / "exhibit" / "references" / "agents-md.md").read_text(encoding="utf-8")

    def test_writes_only_after_a_yes(self):
        self.assertIn("write nothing until the user says yes", self.command)
        self.assertIn("Write `AGENTS.md` only after a yes", self.command)
        self.assertIn("Edit only the ones the user picks", self.command)
        self.assertIn("**Ask which to make.**", self.command)
        self.assertIn("Never write or change the file unasked", self.guide)

    def test_numbered_suggestions_with_reasons(self):
        self.assertIn("**Show numbered suggestions.** Each one names the line, what to change, and why", self.command)

    def test_the_skill_uses_it_only_when_asked(self):
        skill = (ROOT / "skills" / "exhibit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Only when the user asks to set up or fix `AGENTS.md`", skill)

    def test_the_guide_matches_claude_codes_rules(self):
        self.assertIn("When the project has no `CLAUDE.md` or `CLAUDE.local.md` (Claude Code 2.1.277 or later)",
                      self.guide)
        self.assertIn("a line `@AGENTS.md`", self.guide)
        self.assertIn("## Definition of done", self.guide)

    def test_the_guides_own_example_passes_the_check(self):
        root = temp_dir(self)
        block = re.search(r"```markdown\n(## Definition of done.*?)```", self.guide, re.S).group(1)
        write(root / "AGENTS.md", "# AGENTS.md\n\n" + block)
        write(root / "docs" / "testing" / "x.csv", "")
        self.assertEqual([f for f in agents.check(root) if f.problem], [])


if __name__ == "__main__":
    unittest.main()
