# Architecture and deployment documents

Two Word documents describe the project as it is now. You write the Markdown, and Exhibit builds the Word files from it.

| You edit | Exhibit builds | Update it when |
|---|---|---|
| `docs/architecture/Architecture.md` | `Architecture.docx` | The parts, how they connect, the stored data, a main screen or a main command changes, or a decision is made |
| `docs/deployment/Deployment.md` | `Deployment.docx` | Requirements, setup, settings, release, checks or rollback change |

The Markdown is a complete document too, so nobody needs Word. Other apps that open `.docx` files work as well.

## Writing them

- **The first time,** `docs init` creates both from a template, with a `<!-- TODO -->` in each section. During a task, write only the sections your change affects: `docs check` notes the rest, and they don't hold the work up. When the user asks, or during `/exhibit:init`, read the code and write them all. If a section doesn't apply, say why in one line instead of deleting it.
- **After that,** change only what your task changed. Correct or remove what's no longer true. Don't add a history: Git has that.
- Describe what exists, not what's planned. Check names, paths and commands against the code.
- Write for someone new to the project. They should be able to deploy it using only `Deployment.md`.
- Name each secret and where it's kept. Never include its value, customer data or internal addresses.
- If the user already has documents like these elsewhere, ask before starting new ones.

## Screens

If the project has a UI, show each main screen. Take the picture from the running app, with demo data:

```
exhibit.py shot http://localhost:3000/orders docs/architecture/images/orders.png
```

Open it, then add it on a line of its own. The text in square brackets becomes the caption, so write what it shows:

```markdown
![Orders page, with the Export button above the table](images/orders.png)
```

When a screen changes, replace the picture under the same name. Delete pictures that are no longer used.

## Commands

If there's no UI, show the main commands with their real output. Write only the command, and mark the block `captured`:

````markdown
```console captured
$ python app.py --help
```
````

Then run `exhibit.py docs capture`. It runs each command from the repo root, fills in what it prints, and adds a code that shows the output wasn't typed by hand.

- Every command runs again each time, so use only commands that are quick, work on any computer, and change nothing. Check with `docs capture --dry-run`.
- Run it again after changing what a command prints.
- Never type or edit the output yourself. If it's wrong, the program is wrong.

## Diagrams

Write them as Mermaid flowcharts. GitHub draws them in the Markdown, and Exhibit draws them in Word:

````markdown
```mermaid
flowchart LR
  user([Customer]) -->|opens| web[Web app]
  web -->|reads and writes| db[(Orders database)]
  web --> check{Paid?}
```
````

- Use `LR` (left to right) or `TD` (top to bottom). Shapes are `[box]`, `([rounded])`, `[(store)]`, `{choice}` and `((circle))`.
- Arrows are `-->`, `-.->` and `==>`, with or without a label.
- Other Mermaid features, such as `subgraph` or sequence diagrams, can't be drawn in Word. Split the diagram into simple ones, or use a picture.
- Keep it to about ten boxes. Use two diagrams rather than one crowded one.

## What else you can use

Headings, bold, italic, `code`, links, numbered and bulleted lists, tables, quotes and code blocks. HTML doesn't work in the Word file.

## Building and checking

| Command | What it does |
|---|---|
| `exhibit.py docs build` | Rebuilds whatever is out of date, including the test workbook |
| `exhibit.py docs check` | Lists text that's still missing, broken links, missing pictures, edited output, and Word files that are out of date |

| Message | What to do |
|---|---|
| The Word file was changed by hand | Someone edited it in Word. Show the user what they changed, put it in the `.md` file, then run `docs build --overwrite` |
| The Word file can't be written | It's open in another program. Ask the user to close it, then build again |
| Git conflict in a `.docx` | Merge the `.md` file first. Keep either copy of the `.docx`, then build |
