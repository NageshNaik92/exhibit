import sys
import unittest
from unittest import mock

from tests.helpers import ROOT, temp_dir, write

import check_stdlib


class StdlibGuardTest(unittest.TestCase):
    def test_scripts_use_only_the_standard_library(self):
        self.assertEqual(check_stdlib.outside_imports(ROOT / "scripts"), [])

    def test_flags_outside_imports_and_allows_local_ones(self):
        folder = temp_dir(self)
        write(folder / "core" / "__init__.py", "from . import paths\nimport json\n")
        write(folder / "main.py", "import os.path\nimport core\n\ndef run():\n    from yaml import load\n")
        self.assertEqual(check_stdlib.outside_imports(folder), [("main.py", 5, "yaml")])

    def test_bundled_list_for_older_pythons(self):
        # Python 3.8 and 3.9 don't have this attribute, so the bundled list is used.
        with mock.patch.object(sys, "stdlib_module_names", check_stdlib.STDLIB_38, create=True):
            self.assertEqual(check_stdlib.outside_imports(ROOT / "scripts"), [])
        self.assertNotIn("tomllib", check_stdlib.STDLIB_38)


if __name__ == "__main__":
    unittest.main()
