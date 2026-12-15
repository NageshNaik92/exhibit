import unittest

from tests import helpers  # noqa: F401  (adds scripts/ to the path)

from exhibit_core.claims import is_claim

CLAIMS = (
    "Done!", "done", "Done ✅", "All set 🎉", "I fixed the login bug.", "I've added the export button to the Orders page.",
    "The fix is complete.", "Implemented the parser and its tests.", "All tests pass.", "All 41 tests passed.", "It works now.",
    "The page is now working.", "Everything works as expected.", "This is ready to merge.", "Ready for review",
    "The totals are correct.\n\nVERDICT: DONE", "**VERDICT: DONE WITH 1 UNVERIFIED**\nNeed to check separately: #3 a phone",
    "Done. Want me to commit it?", "Fixed it! Would you like a test as well?",
    "I fixed the bug where the form was not working.", "I couldn't run the browser test. The rest is done.",
    "Complete.", "The refactor is finished: see `app.py`.", "After the change, all tests pass.",
    "- Added a button\n- Tests pass", "I’ve updated the model.",
)

NOT_CLAIMS = (
    "", None, 5, "I need your Snowflake credentials to continue.", "I've added the model, but I need your credentials to run it.",
    "This is not done yet.", "It isn't finished.", "The work isn't complete.", "VERDICT: NOT DONE", "**Verdict:** BLOCKED\nNeeds: access",
    "I fixed the parser, but 2 tests still fail.\nVERDICT: NOT DONE", "Two tests are failing.", "I'm blocked on the schema.",
    "Which database should I use?", "I finished the first part. Which database should I use for the rest?", "Is it done?",
    "Once the tests pass, I'll open a pull request.", "When you're done, restart the server.", "That can be done in two ways.",
    "This works by hashing every file.", "How it works: the hook reads the file.", "The table has a fixed-width layout and a fixed size.",
    "Here is the complete list of files.", "You could run `make done`.", "```\nprint('All tests pass')\n```", "The tests will pass if you set the flag.",
    "It will be fixed in the next version.", "The function returns a list.", "The hook isn't working.", "I'm working on it.",
    "I partly implemented it.", "I haven't finished the export.", "This needs to be completed first.",
)


class ClaimTest(unittest.TestCase):
    def test_claims(self):
        for text in CLAIMS:
            with self.subTest(text=text):
                self.assertTrue(is_claim(text))

    def test_everything_else(self):
        for text in NOT_CLAIMS:
            with self.subTest(text=text):
                self.assertFalse(is_claim(text))


if __name__ == "__main__":
    unittest.main()
