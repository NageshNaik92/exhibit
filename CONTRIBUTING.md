# Contributing

Thank you for helping. Bug reports, questions about confusing steps and small fixes are all welcome.

## Reporting a problem

[Open an issue](https://github.com/nageshnaik92/exhibit/issues/new/choose) and say:
- what you asked the agent
- what you saw
- your agent and its version, your operating system and your Python version

Leave out anything private: company names, table names you can't share, credentials, or customer data. For a security problem, see [SECURITY.md](SECURITY.md) instead.

## Before you change code

For anything bigger than a small fix, open an issue first, so we can agree on the approach before you spend time on it.

The rules that keep Exhibit easy to install:
- **Python standard library only** in `scripts/`. Python 3.8 or later. CI checks this with `scripts/check_stdlib.py`.
- **Nothing that connects to the network.** Exhibit runs the project's own tools and nothing else.
- **Data checks stay read-only.** Every query in `skills/exhibit/references/sql/` must only read.
- **Works without Office.** The Excel and Word files are built from text files, and every document must also read well as Markdown.
- **Windows, macOS and Linux** behave the same. Use Python rather than shell scripts.

## Making a change

1. Fork the repo and create a branch.
2. Make the change, with tests in `tests/`.
3. Run the tests:

   ```
   python tests/run.py
   python scripts/check_stdlib.py
   ```

   `tests/run.py` runs the same tests as `python -m unittest discover -s tests`, 4 modules at a time, in under half the time.

   If you meant to change what Exhibit tells the agent, the recorded sessions in `tests/fixtures/sessions/` will fail. Record their answers again with `EXHIBIT_UPDATE_REPLAYS=1 python -m unittest tests.test_replay`, and read the diff before you commit it.

   To add a session captured from a live run: set `EXHIBIT_RECORD` to an empty folder outside the project, start Claude Code with this plugin and do one task, then run `python tests/record_replay.py <folder>/<session>.jsonl <name> "<what it shows>"`. It writes the test only if every replayed answer matches the live one. The file holds the project's files and command output, masked for known secret formats: read it before you commit it.

4. Use Exhibit on its own work. Load your copy of the plugin, then ask for the change as you would in any project:

   ```
   claude --plugin-dir /path/to/your/exhibit
   ```

   This writes `.evidence/` and updates the documents in `docs/`. Run `python scripts/exhibit.py docs check` before you open the pull request.

5. Add a line to `CHANGELOG.md` under **Unreleased**.
6. Open a pull request using the template. Paste the evidence table (from `/exhibit:pr`) into it. Don't change the version: the maintainer sets it when releasing.

## Changing the skill, or supporting a new model

Every line of the skill costs tokens in every task, so a change must catch more, cost less or fix a risk. Otherwise it comes out.

1. Read `SKILL.md` and the guides from start to finish. Each instruction should be a plain sentence with its reason, agree with the others, and still be needed by the newest model. Remove what isn't.
2. Run the evals on Haiku, Sonnet and Opus: the **Evals** workflow on GitHub, or `claude plugin eval . --no-publish` on macOS or Linux.
3. Run the [benchmark](benchmark/README.md) before and after, and keep the change only if it earns its place.
4. Update the model and the date in [the guide](docs/guide.md#models).

Do this before each release, and again when a new Claude model comes out.

## Writing for users

The skill, the guides and the README are read by people new to Exhibit and by agents. Keep sentences short and plain, say what the user sees and does, and say plainly what hasn't been tested.

## Licence

By contributing, you agree that your contribution is released under the [MIT licence](LICENSE).
