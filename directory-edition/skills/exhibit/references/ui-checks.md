# UI checks

A UI criterion is proven by a screenshot that you opened and described.

**Use this when** the change touches `*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `*.html`, `*.css`, `*.scss` or page templates, or a criterion mentions a page, screen, button or layout.

## 1. Find the running app

Use the address the user gave you. Otherwise look at the scripts in `package.json` or the project's README, then try ports 3000, 5173, 8000 and 8080. If the app isn't running and there's a documented way to start it, start it, and stop it when you finish. If you can't tell how, ask.

Check that it's this project's app and that it has your latest change: another project may be using the same port.

## 2. Pick a tool

Use the first one that works:

| Tool | Command |
|---|---|
| A browser tool you have | Save its picture in `shots/` |
| Playwright, if the project already has it | Its screenshot command, as the project's own scripts or Playwright's documentation show |
| None | Mark the row `UNVERIFIED (no browser tool)` |

If the page doesn't open, returns an error such as 404, or doesn't have the element, fix the cause. Don't work around it by taking a picture of something else.

When the page needs a sign-in that your browser tool can't give: if the project has its own screenshot script that signs in with a test account, use it as the check, such as `check: <the project's screenshot script>`, then open the picture as for any screenshot. Otherwise the row is `UNVERIFIED (needs sign-in)`. Never sign in with the user's own account or type sign-in values into a command.

Never add a browser or Playwright without asking.

## 3. Take one screenshot per criterion

- Save it in `shots/` in the task folder, named `<criterion number>-<what it shows>`, in the format your screenshot tool writes.
- Make the state visible. For "shows an error when the email is empty", the picture must show the error, not the empty form.
- Add one at a phone's size when the criterion mentions phones or the change affects the layout.
- Use demo data. Never take a picture of sign-in values or real customer records.

## 4. Look at it

Open each picture and write in the Proof cell what you can see, not what you expected: `Export button visible top right, above the table · <the screenshot's path in shots/>`.

Look for what would make it wrong: a spinner, an error, a sign-in page, missing styles, cut-off text, the old version. A saved file only proves that a picture was taken. If the picture doesn't show the criterion, the row isn't a `PASS`.

## 5. Check what actions do

For anything that happens after a click, record the action and what changed:

| Action | What to record |
|---|---|
| Exported file | File name, size, and that it opens |
| Navigation | The new address and what the page shows |
| Message | Its exact words |
| Saved change | That it's still there after reloading |

## 6. Update the architecture document

If a main screen is new or looks different, take a tidy picture for `docs/architecture/images/` too, and show it in `Architecture.md` with a sentence about what it shows.
