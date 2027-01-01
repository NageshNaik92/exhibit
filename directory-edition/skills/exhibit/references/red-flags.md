# Red flags

If you notice one of these thoughts, stop and run the check.

| The thought | Why it doesn't hold |
|---|---|
| "It's a one-line change" | One-line joins are how tables fan out. A small change needs a small table, not no table |
| "The build passed" | The build shows that it compiles and runs, not that the numbers are right |
| "I ran the tests earlier" | If you've edited anything since, you tested different code |
| "It should work now" | "Should" means you haven't checked |
| "The helper said it passed" | That's a claim. Open the proof |
| "That test was already failing" | Maybe. Prove it, then record it as `FAIL` and say so |
| "I'll call it UNVERIFIED" (after seeing it fail) | A check that ran and failed is `FAIL` |
| "The criterion was too strict" | It was right when you wrote it. Changing it needs a reason other than failing it |
| "I'll make this first edit, then start" | That edit is where the criteria get skipped. Start the task and write `CRITERIA.md` before it. If you've edited already, say so on a `Changed:` line |
| "I'll write the criteria now, to match what I built" | Then they only describe your work. Say that you wrote them late on a `Changed:` line |
| "The user is in a hurry" | A wrong "done" costs them more time than the check |
| "I can't check this, so I'll leave it out" | Keep the row and mark it `UNVERIFIED (<reason>)` |

## Example 1: data

**The thought:** "Row count went from 1,204 to 3,011. The request was to add item data, so more rows make sense."

**The problem:** the table is meant to have one row per order. The explanation was made up to fit the number.

**Instead:** run the key check. 3,011 rows with 1,204 distinct keys is a fan-out, so the row is `FAIL` and the verdict is `NOT DONE`. "The change is explained" means you can show the cause, for example 12 new rows that match 12 new orders in the source.

## Example 2: UI

**The thought:** "I took the screenshot and the command exited 0, so the button is there."

**The problem:** exit code 0 means a picture was saved. It could show a login page, a spinner or an error.

**Instead:** open the image and write down what you see: `Export button visible top right · <the screenshot's path in shots/>`. If it shows a login page, the criterion isn't proven.
