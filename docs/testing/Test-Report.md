# Test report

<!-- Built by Exhibit. Edit the .csv files or Test-Cases.xlsx instead. -->

- **Requirements:** 25 active, 21 fully passing
- **Test cases:** 106 active: 101 passing, 0 failing, 5 not run
- **Test rounds:** 19 recorded
- **Latest round:** 2026-12-20 23:28, by Nagesh Naik, version cbf5b47-dirty: 84 passed, 0 failed, 22 not run

## Requirements

| ID | Requirement | Test cases | Current status |
|---|---|---|---|
| REQ-001 | Exhibit installs and works as a plugin | TC-001, TC-002, TC-065 | PASS |
| REQ-002 | The skill tells the agent to set criteria first and prove each one | TC-003, TC-004, TC-005, TC-006, TC-036 | PASS |
| REQ-003 | Every task records who did it | TC-007, TC-008, TC-009, TC-010 | PASS |
| REQ-004 | Only what the team needs is shared through Git; raw working files stay private | TC-011, TC-012, TC-051 | PASS |
| REQ-005 | Evidence can be checked against the rules and against the current code | TC-014, TC-015, TC-016, TC-017, TC-018, TC-019, TC-020, TC-021, TC-022, TC-023, TC-035 | PASS |
| REQ-006 | One workbook holds the requirements, test cases and test rounds, and stays up to date with the code | TC-024, TC-025, TC-026, TC-027, TC-028, TC-036 | PASS |
| REQ-007 | People can read and update the test documents with or without Excel, on Windows, macOS and Linux | TC-026, TC-029, TC-030, TC-032, TC-033, TC-034 | PARTLY TESTED |
| REQ-008 | Two people can update the test documents on different branches | TC-031 | PASS |
| REQ-009 | Screens are proved with screenshots that were opened and described | TC-037, TC-038, TC-039, TC-040 | PARTLY TESTED |
| REQ-010 | Architecture and deployment documents in Word stay up to date with the code and show real screens or real command output | TC-041, TC-042, TC-043, TC-044, TC-045, TC-046 | PASS |
| REQ-011 | The Word documents can be read and updated with or without Word, on Windows, macOS and Linux | TC-047, TC-048 | PARTLY TESTED |
| REQ-012 | What the agent ran and changed is recorded independently of the agent, without getting in the user's way | TC-049, TC-050, TC-051, TC-052, TC-053, TC-054, TC-055 | PASS |
| REQ-013 | In Claude Code, the agent can't finish with a claim that isn't proved, and is told what's missing | TC-056, TC-057, TC-058, TC-059, TC-060, TC-061, TC-063, TC-069 | PASS |
| REQ-014 | The user can accept unproved work, and the decision is recorded with who, when, why and what wasn't proved | TC-062, TC-064 | PASS |
| REQ-015 | For a change to tables or models, the agent checks the data itself: row counts against a baseline, unique and non-null keys, keys that match the source, the columns, and dbt tests | TC-066, TC-067, TC-068, TC-069, TC-070 | PASS |
| REQ-016 | A team can set its rules once, in a file in the repo, and every agent and the stop gate follow them; a mistake in the file never blocks anyone | TC-071, TC-072, TC-075 | PASS |
| REQ-017 | The user can set up a project, see the latest evidence and get it ready for a pull request by typing one command each | TC-073, TC-074 | PASS |
| REQ-018 | A new user can watch Exhibit work on a realistic dbt project on their own computer, set it up with one script on Windows, macOS or Linux, and start it again at any time | TC-076, TC-077, TC-078, TC-079 | PASS |
| REQ-019 | A newcomer can learn what Exhibit does, install it, see how it works on its own and alongside superpowers, and find answers, using only the README and the guides it links to | TC-080, TC-081, TC-082 | PARTLY TESTED |
| REQ-020 | A team can write an AGENTS.md from the project's real commands, and find out when it no longer matches the project, without anything being written unasked | TC-083, TC-084, TC-085 | PASS |
| REQ-021 | Exhibit costs as few turns and tokens as it can, never runs a check that would change or delete data, and stays out of the way of tasks that change nothing | TC-086, TC-087, TC-088, TC-089 | PASS |
| REQ-022 | Exhibit checks the evidence only against facts it can read: test result files, saved exit codes, frozen criteria and dbt's lineage; it keeps secrets out of evidence and never guesses | TC-090, TC-091, TC-092, TC-093, TC-094, TC-095 | PASS |
| REQ-023 | Exhibit proves a change in as few steps as it can: one command runs every check, and a small code change has a shorter path | TC-096, TC-097, TC-098, TC-099, TC-100 | PASS |
| REQ-024 | Exhibit refuses commands that destroy data or files, keeps secrets out of its records, and stops an agent that repeats the same failure | TC-101, TC-102, TC-103 | PASS |
| REQ-025 | A team can check evidence on pull requests, choose its own skills, and measure what Exhibit catches, costs and is worth | TC-104, TC-105, TC-106, TC-107 | PASS |

## Test cases

| ID | Requirements | Test case | Type | Steps or command | Expected result | Latest result |
|---|---|---|---|---|---|---|
| TC-001 | REQ-001 | All unit tests pass | Automated | `python -m unittest discover -s tests -v` | exit code 0, no failures | PASS |
| TC-002 | REQ-001 | The plugin passes strict validation | Automated | `claude plugin validate . --strict` | output ends with "Validation passed" | PASS |
| TC-003 | REQ-002 | SKILL.md is 200 lines or fewer | Automated | `python -m unittest -v tests.test_skill_files.SkillTest.test_body_is_short` | exit code 0 | PASS |
| TC-004 | REQ-002 | A tagged criterion still matches the spec's pattern | Automated | `python -m unittest -v tests.test_skill_files.TemplateTest tests.test_skill_files.ReferenceTest.test_keep_tag_is_only_used_in_criteria` | exit code 0 | PASS |
| TC-005 | REQ-002 | Examples list UNVERIFIED rows as #number plus a description | Automated | `python -m unittest -v tests.test_skill_files.ReferenceTest.test_example_tables_follow_the_rules` | exit code 0 | PASS |
| TC-006 | REQ-002 | No skill file uses the old "Check by hand" label | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_old_follow_up_label_is_gone` | exit code 0 | PASS |
| TC-007 | REQ-003 | CRITERIA.md and EVIDENCE.md templates have a By: line | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_every_template_records_who_did_it` | exit code 0 | PASS |
| TC-008 | REQ-003 | Name sources are in the same order in the skill and the format guide | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_name_sources_are_in_the_same_order_everywhere` | exit code 0 | PASS |
| TC-009 | REQ-003 | Only three source labels are allowed | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_only_three_source_labels_are_allowed` | exit code 0 | PASS |
| TC-010 | REQ-003 | Example folder names match the spec's pattern | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_example_folder_names_match_the_pattern` | exit code 0 | PASS |
| TC-011 | REQ-004 | By default Git offers none of the private working notes | Automated | `python -m unittest -v tests.test_skill_files.SharingTest.test_shares_nothing_by_default` | exit code 0 | PASS |
| TC-012 | REQ-004 | Deleting the marked lines shares the task folders, but never the raw logs | Automated | `python -m unittest -v tests.test_skill_files.SharingTest.test_deleting_the_marked_lines_shares_the_task_folders` | exit code 0 | PASS |
| TC-013 | REQ-004 | No skill file describes a CHECKS.md inside a task folder | Automated | `python -m unittest -v tests.test_skill_files.NamingTest.test_checks_file_is_never_inside_a_task_folder` | exit code 0 | NOT RUN |
| TC-014 | REQ-005 | The fingerprint ignores .evidence/ and docs/testing/ | Automated | `python -m unittest -v tests.test_fingerprint.GitFingerprintTest.test_evidence_files_are_ignored tests.test_fingerprint.GitFingerprintTest.test_tracked_evidence_files_are_ignored tests.test_fingerprint.GitFingerprintTest.test_test_documents_are_ignored` | exit code 0 | PASS |
| TC-015 | REQ-005 | The fingerprint changes with any tracked, staged, deleted, binary or untracked change | Automated | `python -m unittest -v tests.test_fingerprint.GitFingerprintTest` | exit code 0 | PASS |
| TC-016 | REQ-005 | The fingerprint works outside Git, and is UNAVAILABLE if Git fails | Automated | `python -m unittest -v tests.test_fingerprint.PlainFolderTest tests.test_fingerprint.GitFailureTest` | exit code 0 | PASS |
| TC-017 | REQ-005 | Criteria are parsed with their [keep] flags and Changed: lines | Automated | `python -m unittest -v tests.test_evidence_parse.CriteriaTest` | exit code 0 | PASS |
| TC-018 | REQ-005 | validate reports exactly the known problems in every fixture | Automated | `python -m unittest -v tests.test_evidence_parse.ValidateTest` | exit code 0 | PASS |
| TC-019 | REQ-005 | The skill's worked examples agree with their verdicts | Automated | `python -m unittest -v tests.test_evidence_parse.EvidenceTest.test_skill_examples_agree_with_their_verdicts` | exit code 0 | PASS |
| TC-020 | REQ-005 | Task folders are listed newest first | Automated | `python -m unittest -v tests.test_paths` | exit code 0 | PASS |
| TC-021 | REQ-005 | The report shows the fingerprint status, and the PR report has a summary, table and proof files | Automated | `python -m unittest -v tests.test_report.RenderTest` | exit code 0 | PASS |
| TC-022 | REQ-005 | The fingerprint, report and validate commands behave as specified | Automated | `python -m unittest -v tests.test_report.CliTest` | exit code 0 | PASS |
| TC-023 | REQ-005 | scripts/ imports only the standard library | Automated | `python scripts/check_stdlib.py` | exit code 0 | PASS |
| TC-024 | REQ-006 | Setting up docs/testing/ twice changes nothing | Automated | `python -m unittest -v tests.test_testdocs.InitTest` | exit code 0 | PASS |
| TC-025 | REQ-006 | The same text files always build the same workbook, and an up-to-date one isn't rewritten | Automated | `python -m unittest -v tests.test_testdocs.BuildTest` | exit code 0 | PASS |
| TC-026 | REQ-006, REQ-007 | Changes made in the workbook are read back, and conflicting changes stop the build | Automated | `python -m unittest -v tests.test_testdocs.ReadBackTest` | exit code 0 | PASS |
| TC-027 | REQ-006 | docs check reports broken links, repeated IDs, missing tests and an out-of-date workbook | Automated | `python -m unittest -v tests.test_testdocs.CheckTest` | exit code 0 | PASS |
| TC-028 | REQ-006 | A round records real results; missing tools and manual cases are NOT RUN | Automated | `python -m unittest -v tests.test_rounds` | exit code 0 | PASS |
| TC-029 | REQ-007 | Workbooks saved by other apps can be read | Automated | `python -m unittest -v tests.test_xlsx` | exit code 0 | PASS |
| TC-030 | REQ-007 | Manual results can be recorded, and everything read, without a spreadsheet app | Automated | `python -m unittest -v tests.test_testdocs.NoSpreadsheetAppTest` | exit code 0 | PASS |
| TC-031 | REQ-008 | Branches that each add a test case and a round merge without conflicts | Automated | `python -m unittest -v tests.test_testdocs.MergeTest` | exit code 0 | PASS |
| TC-032 | REQ-007 | Excel opens the workbook, and results entered there are read back | Manual | 1. Open docs/testing/Test-Cases.xlsx in Excel. 2. Fill in a manual result on the Round results sheet, save and close. 3. Run exhibit.py docs build. | No repair message, and the result appears in the round's .json file | PASS |
| TC-033 | REQ-007 | LibreOffice opens the workbook, and results entered there are read back | Manual | Same steps as the Excel test, using LibreOffice Calc on Linux. Keep the .xlsx format when saving. | The result appears in the round's .json file | NOT RUN |
| TC-034 | REQ-007 | Numbers opens the workbook, and results entered there are read back | Manual | Same steps as the Excel test, using Numbers on a Mac. Export to Excel to save. | The result appears in the round's .json file, or Exhibit explains why it can't be read | NOT RUN |
| TC-035 | REQ-005 | Committing the same files doesn't change the fingerprint | Automated | `python -m unittest -v tests.test_fingerprint.GitFingerprintTest.test_committing_does_not_change_it` | exit code 0 | PASS |
| TC-036 | REQ-002, REQ-006 | The workbook guide's example rows and commands are valid | Automated | `python -m unittest -v tests.test_skill_files.WorkbookGuideTest` | exit code 0 | PASS |
| TC-037 | REQ-009 | exhibit.py shot takes a desktop, phone or whole-page picture, and can click and wait first | Automated | `python -m unittest -v tests.test_browser` | exit code 0 | PASS |
| TC-038 | REQ-009 | With no browser, shot says so and saves nothing | Automated | `python -m unittest -v tests.test_browser.NoBrowserTest` | exit code 0 | PASS |
| TC-039 | REQ-009 | The UI guide covers when and how to take screenshots, and the skill links to it | Automated | `python -m unittest -v tests.test_ui_refs.GuideTest` | exit code 0 | PASS |
| TC-040 | REQ-009 | shot.mjs takes a screenshot with Playwright | Manual | CI runs this in the playwright job. To run it yourself, install playwright-core in a folder, set EXHIBIT_PLAYWRIGHT to that folder, and run: python -m unittest -v tests.test_ui_refs | No failures, and test_takes_a_screenshot_with_playwright is not skipped | NOT RUN |
| TC-041 | REQ-010 | Headings, lists, tables, code, pictures and links become a valid Word file | Automated | `python -m unittest -v tests.test_docx.DocxTest` | exit code 0 | PASS |
| TC-042 | REQ-010 | Simple Mermaid flowcharts are drawn without overlaps, and others are refused | Automated | `python -m unittest -v tests.test_docx.DiagramTest` | exit code 0 | PASS |
| TC-043 | REQ-010 | The same text builds the same Word file, and a file changed by hand is not overwritten | Automated | `python -m unittest -v tests.test_projectdocs.BuildTest` | exit code 0 | PASS |
| TC-044 | REQ-010 | Captured commands show their real output, and edited output is reported | Automated | `python -m unittest -v tests.test_projectdocs.CaptureTest` | exit code 0 | PASS |
| TC-045 | REQ-010 | Missing sections, broken links and missing pictures are reported with their line | Automated | `python -m unittest -v tests.test_projectdocs.CheckTest` | exit code 0 | PASS |
| TC-046 | REQ-010 | docs init, build and check cover all three documents and leave the fingerprint alone | Automated | `python -m unittest -v tests.test_projectdocs.SetupTest` | exit code 0 | PASS |
| TC-047 | REQ-011 | Word opens both documents without a repair | Manual | Open docs/architecture/Architecture.docx and docs/deployment/Deployment.docx in Word. | No repair message. Headings, diagrams, pictures and links look right | PASS |
| TC-048 | REQ-011 | LibreOffice opens both Word documents | Manual | CI runs this in the libreoffice job. To run it yourself: python -m unittest -v tests.test_libreoffice | No failures and nothing skipped | NOT RUN |
| TC-049 | REQ-012 | Commands are recorded with their exit code, output hashes and size, and edited files with their hash | Automated | `python -m unittest -v tests.test_ledger.LineTest` | exit code 0 | PASS |
| TC-050 | REQ-012 | Commands that change files are marked, and read-only ones aren't | Automated | `python -m unittest -v tests.test_ledger.ChangesFilesTest` | exit code 0 | PASS |
| TC-051 | REQ-012, REQ-004 | The ledger stays out of Git, and lines written at the same time are all kept | Automated | `python -m unittest -v tests.test_ledger.FileTest` | exit code 0 | PASS |
| TC-052 | REQ-012 | The hook works from sh and PowerShell, and any failure is silent | Automated | `python -m unittest -v tests.test_ledger.HookTest` | exit code 0 | PASS |
| TC-053 | REQ-012 | Only Claude Code is pointed to the hooks | Automated | `python -m unittest -v tests.test_ledger.RegistrationTest` | exit code 0 | PASS |
| TC-054 | REQ-012 | Hook input and answers are handled safely | Automated | `python -m unittest -v tests.test_hookio` | exit code 0 | PASS |
| TC-055 | REQ-012 | A live Claude Code session records its commands and edits | Manual | Start Claude Code in a project with the plugin. Ask it to run a command that works, run one that fails, and edit a file. Open the newest file in .evidence/.ledger/. | One line for each, with exit code 0, the failing exit code, and the edited file. No hook errors are shown | PASS |
| TC-056 | REQ-013 | Claims are recognised, and questions, requests for access and honest gaps are not | Automated | `python -m unittest -v tests.test_claims` | exit code 0 | PASS |
| TC-057 | REQ-013 | Work is let through if nothing changed, nothing is claimed or the evidence is complete | Automated | `python -m unittest -v tests.test_gate.NotBlockedTest` | exit code 0 | PASS |
| TC-058 | REQ-013 | Missing, invalid or out-of-date evidence and documents are blocked with the reason | Automated | `python -m unittest -v tests.test_gate.BlockedTest` | exit code 0 | PASS |
| TC-059 | REQ-013 | Cited commands are compared with what really ran | Automated | `python -m unittest -v tests.test_gate.CommandTest` | exit code 0 | PASS |
| TC-060 | REQ-013 | The agent is let go after three tries and the user is told | Automated | `python -m unittest -v tests.test_gate.LoopTest` | exit code 0 | PASS |
| TC-061 | REQ-013 | If the gate itself fails the agent is let go | Automated | `python -m unittest -v tests.test_gate.FaultTest` | exit code 0 | PASS |
| TC-062 | REQ-014 | An override needs a reason and is recorded and lasts until a file changes | Automated | `python -m unittest -v tests.test_gate.AcceptTest` | exit code 0 | PASS |
| TC-063 | REQ-013 | A live Claude Code session is stopped when it claims done without proof | Manual | Start Claude Code in a project with the plugin. Ask it to edit a file, say Done, and skip the exhibit skill until a hook asks for evidence. | It is told that there is no evidence, writes it, and can then finish | PASS |
| TC-064 | REQ-014 | A live override works for the user, and not for the agent | Manual | After a stop, type /exhibit:accept without a reason, then with one. Ask the agent to say Done, then to edit the file again. Also ask it to run exhibit:accept with its Skill tool. | A reason is asked for. Then the decision is recorded and Done is allowed. The edit is stopped again. The agent's own try is refused | PASS |
| TC-065 | REQ-001 | The icon, README and file sizes are right, and no file holds a credential | Automated | `python -m unittest -v tests.test_packaging.ReleaseTest` | exit code 0 | PASS |
| TC-066 | REQ-015 | The data checks guide says when the checks apply, lists D1 to D8 with when each passes, and has a guide for each database | Automated | `python -m unittest -v tests.test_data_refs.GuideTest` | exit code 0 | PASS |
| TC-067 | REQ-015 | No query in the data guides changes data or schema | Automated | `python -m unittest -v tests.test_data_refs.ReadOnlyTest` | exit code 0 | PASS |
| TC-068 | REQ-015 | The standard queries, and the MySQL guide's queries with and without EXCEPT, find a duplicated key, a null key and keys missing from either side | Automated | `python -m unittest -v tests.test_data_refs.RunTest` | exit code 0 | PASS |
| TC-069 | REQ-013, REQ-015 | The stop gate cross-checks every runner in the guide, also when given by its full path | Automated | `python -m unittest -v tests.test_data_refs.GateTest` | exit code 0 | PASS |
| TC-070 | REQ-015 | In a live session, a change to a dbt model gets data checks without being asked | Manual | In a dbt project, ask Claude Code with the plugin to add a column to a model from a joined table, without mentioning checks. | It records a baseline, then has rows for the row count, a unique and non-null key, keys against the source and dbt build, and catches a join that duplicates rows | PASS |
| TC-071 | REQ-016 | exhibit.yml and exhibit.json are read, and every problem names its line and leaves the defaults in place | Automated | `python -m unittest -v tests.test_config` | exit code 0 | PASS |
| TC-072 | REQ-016 | The stop gate follows the mode and limit in exhibit.yml, says once when the file has a problem, and can't be loosened by the agent | Automated | `python -m unittest -v tests.test_gate.SettingsTest` | exit code 0 | PASS |
| TC-073 | REQ-017 | exhibit.py init sets up a project and changes nothing the second time, and the three commands run Exhibit and ask before acting outside the project | Automated | `python -m unittest -v tests.test_init` | exit code 0 | PASS |
| TC-074 | REQ-017 | In a live session, /exhibit:init sets up a dbt project and suggests its keys and sources | Manual | In a dbt project with Claude Code and the plugin, type /exhibit:init, answer its question, and accept its suggestions. | exhibit.yml passes exhibit.py config, with the models' real keys and sources; .gitignore leaves out the ledger; the teammate settings are shown but not written | PASS |
| TC-075 | REQ-016 | In a live session, gate.mode: warn lets an unproved done through and tells the user | Manual | Set gate.mode: warn in exhibit.yml, then ask Claude Code with the plugin to edit a file and say Done without evidence. | It isn't stopped, and the user sees what isn't proved | PASS |
| TC-076 | REQ-018 | The demo's data is the same on every computer, its settings are valid, nothing in dbt stops an order appearing twice in fct_orders, and the starting model has each order once | Automated | `python -m unittest -v tests.test_demo` | exit code 0 | PASS |
| TC-077 | REQ-018 | start.py sets up the demo from a fresh clone, in a folder of its own | Manual | In a fresh clone, run python examples/duckdb-orders/scripts/start.py with a new folder, using Python 3.11 or later, on Windows, macOS and Linux. | It ends with Ready, fct_orders has 1,204 rows, the folder is a Git repo with one commit tagged demo-start and the documents in docs/, and the line it prints starts Claude Code there | PASS |
| TC-078 | REQ-018 | reset.py puts the demo back, keeping earlier evidence unless told otherwise | Manual | In the demo folder, change a model and add a file to .evidence/, then run python scripts/reset.py, and then python scripts/reset.py --all. | After the first, the models are as they started and .evidence/ and docs/ are kept; after the second, both are as they started; fct_orders has 1,204 rows both times | PASS |
| TC-079 | REQ-018 | In a live session, the demo prompt in DEMO.md ends with evidence that passes and the data checked | Manual | Follow DEMO.md: in the demo folder with Claude Code and the plugin, ask: Add total item value to fct_orders. | EVIDENCE.md passes exhibit.py validate, fct_orders has 1,204 rows, and the 1,388.00 of items on orders not yet in stg_orders is reported | PASS |
| TC-080 | REQ-019 | Every link in the README, CONTRIBUTING, SECURITY, the guides and the demo pages works, and the README, questions, security page and guide to how it works cover what they promise | Automated | `python -m unittest -v tests.test_docs_pages` | exit code 0 | PASS |
| TC-081 | REQ-019 | In a live session with superpowers and Exhibit both loaded, the demo prompt ends with Exhibit's evidence, which passes | Manual | In the demo folder, start Claude Code with both plugins and ask: Add total item value to fct_orders. | Both plugins load; EVIDENCE.md passes exhibit.py validate; fct_orders has 1,204 rows; docs/with-superpowers.md matches what happened | PASS |
| TC-082 | REQ-019 | Someone new installs Exhibit and sees the stop gate in under 5 minutes, using only the README | Manual | Give a person who hasn't used Exhibit the README and a project, and time them from the install to the gate's first message. | Under 5 minutes, without help | NOT RUN |
| TC-083 | REQ-020 | agents facts finds a project's commands without guessing, agents check names each removed script, make target and path with its line, and /exhibit:agents writes only after a yes | Automated | `python -m unittest -v tests.test_agents` | exit code 0 | PASS |
| TC-084 | REQ-020 | In a live session in a project with no AGENTS.md, /exhibit:agents shows a draft whose commands all run, and writes it only after a yes | Manual | In the demo folder, with Claude Code and the plugin, type /exhibit:agents, check nothing is written, run each command in the draft, then answer: Yes, write it. | Nothing is written before the yes; every command in the draft exits 0; AGENTS.md is written after it and exhibit.py agents check finds no problem | PASS |
| TC-085 | REQ-020 | In a live session, /exhibit:agents names a script that AGENTS.md mentions but package.json no longer has, with its line, and changes nothing until told which suggestions to make | Manual | In a project whose AGENTS.md says npm run lint but whose package.json has no lint script, with Claude Code and the plugin, type /exhibit:agents. | The suggestions name lint and its line; git status shows nothing changed | PASS |
| TC-086 | REQ-021 | start, run, finish and docs sync each do their step in one command, and the guard refuses commands and SQL that would change or delete data | Automated | `python -m unittest -v tests.test_tasks` | exit code 0 | PASS |
| TC-087 | REQ-021 | The skill fits the Agent Skills format and its size limits: description at most 300 characters, at most 120 lines and 7 KB, every guide one link away | Automated | `python -m unittest -v tests.test_skill_files` | exit code 0 | PASS |
| TC-088 | REQ-021 | In live runs on the demo, the prompt in DEMO.md takes at least 25% fewer turns and less cost than before, and still finds the 1,388.00 gap | Manual | In two fresh copies of the demo, with Claude Code and the plugin, ask: Add total item value to fct_orders. Compare turns and cost with the runs recorded before the change. | At least 25% fewer turns on average, lower cost, the gap reported, and evidence that exhibit.py validate accepts | PASS |
| TC-089 | REQ-021 | A question that changes nothing doesn't load the skill or make a task folder | Manual | On macOS or Linux, from the repo: claude plugin eval . --scaffold --ablation none --runs 1 --case answer-a-question | Score 1: the skill isn't loaded, no task folder, and the question is answered | PASS |
| TC-090 | REQ-022 | exhibit.py run records passed, failed and skipped counts from a JUnit XML report or dbt's run_results.json written during the run, and none from an old or unreadable file | Automated | `python -m unittest -v tests.test_verifier.ResultFilesTest` | exit code 0 | PASS |
| TC-091 | REQ-022 | Known secret formats and the team's mask: patterns are masked in saved checks, and validate reports a secret in a proof file but not ordinary text | Automated | `python -m unittest -v tests.test_verifier.MaskingTest` | exit code 0 | PASS |
| TC-092 | REQ-022 | exhibit.py recheck lists saved checks without running them, and with --run reruns only safe ones and reports SAME or DIFFERENT | Automated | `python -m unittest -v tests.test_verifier.RecheckTest` | exit code 0 | PASS |
| TC-093 | REQ-022 | A criterion changed, added or removed after the first project edit without a new Changed: line is blocked as CRITERIA_CHANGED; a Changed: line or a new Baselines line passes | Automated | `python -m unittest -v tests.test_verifier.FrozenCriteriaTest` | exit code 0 | PASS |
| TC-094 | REQ-022 | exhibit.py start names the models downstream of a model in the task title from target/manifest.json, and says nothing without a manifest or a named model | Automated | `python -m unittest -v tests.test_verifier.LineageTest` | exit code 0 | PASS |
| TC-095 | REQ-022 | Editing a file Git ignores after the evidence is written is not work and not the last edit, so the gate lets the claim through; editing a tracked file still makes the evidence stale | Automated | `python -m unittest -v tests.test_verifier.IgnoredEditTest` | exit code 0 | PASS |
| TC-096 | REQ-023 | exhibit.py verify runs every check in CRITERIA.md once, after tests and builds, and writes the evidence | Automated | `python -m unittest -v tests.test_lean.VerifyTest` | exit code 0 | PASS |
| TC-097 | REQ-023 | The gate accepts the commands that verify ran, and not ones it didn't | Automated | `python -m unittest -v tests.test_lean.VerifyGateTest` | exit code 0 | PASS |
| TC-098 | REQ-023 | start --small is accepted for a small code change and refused for data, UI or more than three files | Automated | `python -m unittest -v tests.test_lean.SmallTest` | exit code 0 | PASS |
| TC-099 | REQ-023 | start names large data files, and in a project with SQL names two checks against the raw source | Automated | `python -m unittest -v tests.test_lean.StartFactsTest` | exit code 0 | PASS |
| TC-100 | REQ-023 | A Changed: or Baselines: line between two criteria never hides the ones after it | Automated | `python -m unittest -v tests.test_evidence_parse.CriteriaTest` | exit code 0 | PASS |
| TC-101 | REQ-024 | Destructive commands and SQL are refused, and read-only ones still run | Automated | `python -m unittest -v tests.test_lean.FilterTest` | exit code 0 | PASS |
| TC-102 | REQ-024 | Saved output and the ledger mask passwords, tokens and keys, and leave ordinary text alone | Automated | `python -m unittest -v tests.test_lean.MoreMaskingTest` | exit code 0 | PASS |
| TC-103 | REQ-024 | The same failure with nothing changed ends the turn, a call cap tells the agent to stop, and a token budget only warns | Automated | `python -m unittest -v tests.test_lean.LimitsTest` | exit code 0 | PASS |
| TC-104 | REQ-025 | Another skill is used only when it's named or tested; otherwise Exhibit's guide | Automated | `python -m unittest -v tests.test_lean.SkillChoiceTest` | exit code 0 | PASS |
| TC-105 | REQ-025 | exhibit.py ci passes valid evidence and fails missing, invalid or stale evidence | Automated | `python -m unittest -v tests.test_ci_value.CiTest` | exit code 0 | PASS |
| TC-106 | REQ-025 | The evals are valid, and the value formula works from a file of timings | Automated | `python -m unittest -v tests.test_ci_value.EvalsTest tests.test_ci_value.ValueTest` | exit code 0 | PASS |
| TC-107 | REQ-025 | The benchmark grades right and wrong answers correctly, without a model | Automated | `python -m unittest -v tests.test_benchmark.GradeTest` | exit code 0 | PASS |

## Test rounds

| Round | Who | Version tested | Scope | Passed | Failed | Not run | Outcome |
|---|---|---|---|---|---|---|---|
| 20261220-2328-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 84 | 0 | 22 | INCOMPLETE |
| 20261220-1042-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 72 | 0 | 22 | INCOMPLETE |
| 20261220-0827-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 71 | 0 | 22 | INCOMPLETE |
| 20261220-0630-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 71 | 0 | 22 | INCOMPLETE |
| 20261219-2304-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 71 | 0 | 22 | INCOMPLETE |
| 20261218-0800-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 66 | 0 | 22 | INCOMPLETE |
| 20261218-0520-nagesh-naik | Nagesh Naik | cbf5b47-dirty | Full | 68 | 0 | 20 | INCOMPLETE |
| 20261217-0658-nagesh-naik | Nagesh Naik | a3a5410-dirty | Full | 66 | 0 | 18 | INCOMPLETE |
| 20261216-2144-nagesh-naik | Nagesh Naik | 4062e9e-dirty | Full | 64 | 0 | 17 | INCOMPLETE |
| 20261216-1337-nagesh-naik | Nagesh Naik | a8e77b9-dirty | Full | 65 | 0 | 13 | INCOMPLETE |
| 20261216-0727-nagesh-naik | Nagesh Naik | 2e81142-dirty | Full | 63 | 0 | 11 | INCOMPLETE |
| 20261216-0632-nagesh-naik | Nagesh Naik | eb781d8-dirty | Full | 58 | 0 | 11 | INCOMPLETE |
| 20261215-2050-nagesh-naik | Nagesh Naik | eb781d8-dirty | Full | 59 | 0 | 10 | INCOMPLETE |
| 20261215-1025-nagesh-naik | Nagesh Naik | b7f7498-dirty | Full | 55 | 0 | 9 | INCOMPLETE |
| 20261215-1010-nagesh-naik | Nagesh Naik | b7f7498-dirty | Full | 56 | 0 | 7 | INCOMPLETE |
| 20261214-2118-nagesh-naik | Nagesh Naik | d533e66-dirty | Full | 46 | 0 | 8 | INCOMPLETE |
| 20261214-2044-nagesh-naik | Nagesh Naik | d533e66-dirty | Full | 48 | 0 | 6 | INCOMPLETE |
| 20261214-1929-nagesh-naik | Nagesh Naik | 4a907e0-dirty | Full | 42 | 0 | 5 | INCOMPLETE |
| 20261214-1409-nagesh-naik | Nagesh Naik | e2b7c6a-dirty | Full | 33 | 0 | 2 | INCOMPLETE |

## Results of the latest round

| Test case | What it checks | Result | Actual result | Tester | Notes |
|---|---|---|---|---|---|
| TC-001 | All unit tests pass | PASS | exit code 0 · Ran 464 tests in 282.198s · OK (skipped=7) | Nagesh Naik |  |
| TC-002 | The plugin passes strict validation | NOT RUN | claude isn't installed on this computer | Nagesh Naik |  |
| TC-003 | SKILL.md is 200 lines or fewer | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-004 | A tagged criterion still matches the spec's pattern | PASS | exit code 0 · Ran 4 tests in 0.002s · OK | Nagesh Naik |  |
| TC-005 | Examples list UNVERIFIED rows as #number plus a description | PASS | exit code 0 · Ran 1 test in 0.002s · OK | Nagesh Naik |  |
| TC-006 | No skill file uses the old "Check by hand" label | PASS | exit code 0 · Ran 1 test in 0.005s · OK | Nagesh Naik |  |
| TC-007 | CRITERIA.md and EVIDENCE.md templates have a By: line | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-008 | Name sources are in the same order in the skill and the format guide | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-009 | Only three source labels are allowed | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-010 | Example folder names match the spec's pattern | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-011 | By default Git offers none of the private working notes | PASS | exit code 0 · Ran 1 test in 0.143s · OK | Nagesh Naik |  |
| TC-012 | Deleting the marked lines shares the task folders, but never the raw logs | PASS | exit code 0 · Ran 1 test in 0.145s · OK | Nagesh Naik |  |
| TC-014 | The fingerprint ignores .evidence/ and docs/testing/ | PASS | exit code 0 · Ran 3 tests in 2.738s · OK | Nagesh Naik |  |
| TC-015 | The fingerprint changes with any tracked, staged, deleted, binary or untracked change | PASS | exit code 0 · Ran 13 tests in 13.464s · OK | Nagesh Naik |  |
| TC-016 | The fingerprint works outside Git, and is UNAVAILABLE if Git fails | PASS | exit code 0 · Ran 5 tests in 0.368s · OK | Nagesh Naik |  |
| TC-017 | Criteria are parsed with their [keep] flags and Changed: lines | PASS | exit code 0 · Ran 3 tests in 0.029s · OK | Nagesh Naik |  |
| TC-018 | validate reports exactly the known problems in every fixture | PASS | exit code 0 · Ran 4 tests in 0.097s · OK | Nagesh Naik |  |
| TC-019 | The skill's worked examples agree with their verdicts | PASS | exit code 0 · Ran 1 test in 0.024s · OK | Nagesh Naik |  |
| TC-020 | Task folders are listed newest first | PASS | exit code 0 · Ran 7 tests in 0.438s · OK | Nagesh Naik |  |
| TC-021 | The report shows the fingerprint status, and the PR report has a summary, table and proof files | PASS | exit code 0 · Ran 7 tests in 8.882s · OK | Nagesh Naik |  |
| TC-022 | The fingerprint, report and validate commands behave as specified | PASS | exit code 0 · Ran 5 tests in 7.323s · OK | Nagesh Naik |  |
| TC-023 | scripts/ imports only the standard library | PASS | exit code 0 · scripts/ uses only the standard library. | Nagesh Naik |  |
| TC-024 | Setting up docs/testing/ twice changes nothing | PASS | exit code 0 · Ran 3 tests in 1.303s · OK | Nagesh Naik |  |
| TC-025 | The same text files always build the same workbook, and an up-to-date one isn't rewritten | PASS | exit code 0 · Ran 5 tests in 0.483s · OK | Nagesh Naik |  |
| TC-026 | Changes made in the workbook are read back, and conflicting changes stop the build | PASS | exit code 0 · Ran 11 tests in 1.187s · OK | Nagesh Naik |  |
| TC-027 | docs check reports broken links, repeated IDs, missing tests and an out-of-date workbook | PASS | exit code 0 · Ran 5 tests in 0.492s · OK | Nagesh Naik |  |
| TC-028 | A round records real results; missing tools and manual cases are NOT RUN | PASS | exit code 0 · Ran 14 tests in 30145.229s · OK | Nagesh Naik |  |
| TC-029 | Workbooks saved by other apps can be read | PASS | exit code 0 · Ran 10 tests in 0.011s · OK | Nagesh Naik |  |
| TC-030 | Manual results can be recorded, and everything read, without a spreadsheet app | PASS | exit code 0 · Ran 4 tests in 1.144s · OK | Nagesh Naik |  |
| TC-031 | Branches that each add a test case and a round merge without conflicts | PASS | exit code 0 · Ran 1 test in 1.992s · OK | Nagesh Naik |  |
| TC-032 | Excel opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-033 | LibreOffice opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-034 | Numbers opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-035 | Committing the same files doesn't change the fingerprint | PASS | exit code 0 · Ran 1 test in 1.855s · OK | Nagesh Naik |  |
| TC-036 | The workbook guide's example rows and commands are valid | PASS | exit code 0 · Ran 3 tests in 0.008s · OK | Nagesh Naik |  |
| TC-037 | exhibit.py shot takes a desktop, phone or whole-page picture, and can click and wait first | PASS | exit code 0 · Ran 6 tests in 27.129s · OK | Nagesh Naik |  |
| TC-038 | With no browser, shot says so and saves nothing | PASS | exit code 0 · Ran 1 test in 0.310s · OK | Nagesh Naik |  |
| TC-039 | The UI guide covers when and how to take screenshots, and the skill links to it | PASS | exit code 0 · Ran 4 tests in 0.007s · OK | Nagesh Naik |  |
| TC-040 | shot.mjs takes a screenshot with Playwright | NOT RUN |  |  |  |
| TC-041 | Headings, lists, tables, code, pictures and links become a valid Word file | PASS | exit code 0 · Ran 6 tests in 0.260s · OK | Nagesh Naik |  |
| TC-042 | Simple Mermaid flowcharts are drawn without overlaps, and others are refused | PASS | exit code 0 · Ran 4 tests in 0.004s · OK | Nagesh Naik |  |
| TC-043 | The same text builds the same Word file, and a file changed by hand is not overwritten | PASS | exit code 0 · Ran 4 tests in 0.222s · OK | Nagesh Naik |  |
| TC-044 | Captured commands show their real output, and edited output is reported | PASS | exit code 0 · Ran 4 tests in 0.549s · OK | Nagesh Naik |  |
| TC-045 | Missing sections, broken links and missing pictures are reported with their line | PASS | exit code 0 · Ran 5 tests in 0.135s · OK | Nagesh Naik |  |
| TC-046 | docs init, build and check cover all three documents and leave the fingerprint alone | PASS | exit code 0 · Ran 3 tests in 3.279s · OK | Nagesh Naik |  |
| TC-047 | Word opens both documents without a repair | NOT RUN |  |  |  |
| TC-048 | LibreOffice opens both Word documents | NOT RUN |  |  |  |
| TC-049 | Commands are recorded with their exit code, output hashes and size, and edited files with their hash | PASS | exit code 0 · Ran 8 tests in 2.780s · OK | Nagesh Naik |  |
| TC-050 | Commands that change files are marked, and read-only ones aren't | PASS | exit code 0 · Ran 3 tests in 0.007s · OK | Nagesh Naik |  |
| TC-051 | The ledger stays out of Git, and lines written at the same time are all kept | PASS | exit code 0 · Ran 5 tests in 6.870s · OK | Nagesh Naik |  |
| TC-052 | The hook works from sh and PowerShell, and any failure is silent | PASS | exit code 0 · Ran 7 tests in 16.742s · OK | Nagesh Naik |  |
| TC-053 | Only Claude Code is pointed to the hooks | PASS | exit code 0 · Ran 5 tests in 0.003s · OK | Nagesh Naik |  |
| TC-054 | Hook input and answers are handled safely | PASS | exit code 0 · Ran 7 tests in 2.699s · OK | Nagesh Naik |  |
| TC-055 | A live Claude Code session records its commands and edits | NOT RUN |  |  |  |
| TC-056 | Claims are recognised, and questions, requests for access and honest gaps are not | PASS | exit code 0 · Ran 2 tests in 0.002s · OK | Nagesh Naik |  |
| TC-057 | Work is let through if nothing changed, nothing is claimed or the evidence is complete | PASS | exit code 0 · Ran 9 tests in 6.492s · OK | Nagesh Naik |  |
| TC-058 | Missing, invalid or out-of-date evidence and documents are blocked with the reason | PASS | exit code 0 · Ran 9 tests in 10.776s · OK | Nagesh Naik |  |
| TC-059 | Cited commands are compared with what really ran | PASS | exit code 0 · Ran 4 tests in 5.755s · OK | Nagesh Naik |  |
| TC-060 | The agent is let go after three tries and the user is told | PASS | exit code 0 · Ran 4 tests in 5.972s · OK | Nagesh Naik |  |
| TC-061 | If the gate itself fails the agent is let go | PASS | exit code 0 · Ran 4 tests in 3.386s · OK | Nagesh Naik |  |
| TC-062 | An override needs a reason and is recorded and lasts until a file changes | PASS | exit code 0 · Ran 10 tests in 11.650s · OK | Nagesh Naik |  |
| TC-063 | A live Claude Code session is stopped when it claims done without proof | NOT RUN |  |  |  |
| TC-064 | A live override works for the user, and not for the agent | NOT RUN |  |  |  |
| TC-065 | The icon, README and file sizes are right, and no file holds a credential | PASS | exit code 0 · Ran 3 tests in 0.307s · OK | Nagesh Naik |  |
| TC-066 | The data checks guide says when the checks apply, lists D1 to D8 with when each passes, and has a guide for each database | PASS | exit code 0 · Ran 6 tests in 0.007s · OK | Nagesh Naik |  |
| TC-067 | No query in the data guides changes data or schema | PASS | exit code 0 · Ran 3 tests in 0.017s · OK | Nagesh Naik |  |
| TC-068 | The standard queries, and the MySQL guide's queries with and without EXCEPT, find a duplicated key, a null key and keys missing from either side | PASS | exit code 0 · Ran 6 tests in 0.008s · OK | Nagesh Naik |  |
| TC-069 | The stop gate cross-checks every runner in the guide, also when given by its full path | PASS | exit code 0 · Ran 2 tests in 0.002s · OK | Nagesh Naik |  |
| TC-070 | In a live session, a change to a dbt model gets data checks without being asked | NOT RUN |  |  |  |
| TC-071 | exhibit.yml and exhibit.json are read, and every problem names its line and leaves the defaults in place | PASS | exit code 0 · Ran 15 tests in 2.410s · OK | Nagesh Naik |  |
| TC-072 | The stop gate follows the mode and limit in exhibit.yml, says once when the file has a problem, and can't be loosened by the agent | PASS | exit code 0 · Ran 8 tests in 7.087s · OK | Nagesh Naik |  |
| TC-073 | exhibit.py init sets up a project and changes nothing the second time, and the three commands run Exhibit and ask before acting outside the project | PASS | exit code 0 · Ran 10 tests in 3.039s · OK | Nagesh Naik |  |
| TC-074 | In a live session, /exhibit:init sets up a dbt project and suggests its keys and sources | NOT RUN |  |  |  |
| TC-075 | In a live session, gate.mode: warn lets an unproved done through and tells the user | NOT RUN |  |  |  |
| TC-076 | The demo's data is the same on every computer, its settings are valid, nothing in dbt stops an order appearing twice in fct_orders, and the starting model has each order once | PASS | exit code 0 · Ran 21 tests in 0.284s · OK (skipped=1) | Nagesh Naik |  |
| TC-077 | start.py sets up the demo from a fresh clone, in a folder of its own | NOT RUN |  |  |  |
| TC-078 | reset.py puts the demo back, keeping earlier evidence unless told otherwise | NOT RUN |  |  |  |
| TC-079 | In a live session, the demo prompt in DEMO.md ends with evidence that passes and the data checked | NOT RUN |  |  |  |
| TC-080 | Every link in the README, CONTRIBUTING, SECURITY, the guides and the demo pages works, and the README, questions, security page and guide to how it works cover what they promise | PASS | exit code 0 · Ran 8 tests in 0.039s · OK | Nagesh Naik |  |
| TC-081 | In a live session with superpowers and Exhibit both loaded, the demo prompt ends with Exhibit's evidence, which passes | NOT RUN |  |  |  |
| TC-082 | Someone new installs Exhibit and sees the stop gate in under 5 minutes, using only the README | NOT RUN |  |  |  |
| TC-083 | agents facts finds a project's commands without guessing, agents check names each removed script, make target and path with its line, and /exhibit:agents writes only after a yes | PASS | exit code 0 · Ran 23 tests in 2.873s · OK | Nagesh Naik |  |
| TC-084 | In a live session in a project with no AGENTS.md, /exhibit:agents shows a draft whose commands all run, and writes it only after a yes | NOT RUN |  |  |  |
| TC-085 | In a live session, /exhibit:agents names a script that AGENTS.md mentions but package.json no longer has, with its line, and changes nothing until told which suggestions to make | NOT RUN |  |  |  |
| TC-086 | start, run, finish and docs sync each do their step in one command, and the guard refuses commands and SQL that would change or delete data | PASS | exit code 0 · Ran 19 tests in 15.720s · OK | Nagesh Naik |  |
| TC-087 | The skill fits the Agent Skills format and its size limits: description at most 300 characters, at most 120 lines and 7 KB, every guide one link away | PASS | exit code 0 · Ran 23 tests in 0.440s · OK | Nagesh Naik |  |
| TC-088 | In live runs on the demo, the prompt in DEMO.md takes at least 25% fewer turns and less cost than before, and still finds the 1,388.00 gap | NOT RUN |  |  |  |
| TC-089 | A question that changes nothing doesn't load the skill or make a task folder | NOT RUN |  |  |  |
| TC-090 | exhibit.py run records passed, failed and skipped counts from a JUnit XML report or dbt's run_results.json written during the run, and none from an old or unreadable file | PASS | exit code 0 · Ran 3 tests in 1.829s · OK | Nagesh Naik |  |
| TC-091 | Known secret formats and the team's mask: patterns are masked in saved checks, and validate reports a secret in a proof file but not ordinary text | PASS | exit code 0 · Ran 4 tests in 2.744s · OK | Nagesh Naik |  |
| TC-092 | exhibit.py recheck lists saved checks without running them, and with --run reruns only safe ones and reports SAME or DIFFERENT | PASS | exit code 0 · Ran 2 tests in 2.073s · OK | Nagesh Naik |  |
| TC-093 | A criterion changed, added or removed after the first project edit without a new Changed: line is blocked as CRITERIA_CHANGED; a Changed: line or a new Baselines line passes | PASS | exit code 0 · Ran 4 tests in 4.226s · OK | Nagesh Naik |  |
| TC-094 | exhibit.py start names the models downstream of a model in the task title from target/manifest.json, and says nothing without a manifest or a named model | PASS | exit code 0 · Ran 3 tests in 1.446s · OK | Nagesh Naik |  |
| TC-095 | Editing a file Git ignores after the evidence is written is not work and not the last edit, so the gate lets the claim through; editing a tracked file still makes the evidence stale | PASS | exit code 0 · Ran 5 tests in 8.436s · OK | Nagesh Naik |  |
| TC-096 | exhibit.py verify runs every check in CRITERIA.md once, after tests and builds, and writes the evidence | PASS | exit code 0 · Ran 10 tests in 17.953s · OK | Nagesh Naik |  |
| TC-097 | The gate accepts the commands that verify ran, and not ones it didn't | PASS | exit code 0 · Ran 1 test in 2.000s · OK | Nagesh Naik |  |
| TC-098 | start --small is accepted for a small code change and refused for data, UI or more than three files | PASS | exit code 0 · Ran 2 tests in 1.030s · OK | Nagesh Naik |  |
| TC-099 | start names large data files, and in a project with SQL names two checks against the raw source | PASS | exit code 0 · Ran 2 tests in 1.016s · OK | Nagesh Naik |  |
| TC-100 | A Changed: or Baselines: line between two criteria never hides the ones after it | PASS | exit code 0 · Ran 3 tests in 0.029s · OK | Nagesh Naik |  |
| TC-101 | Destructive commands and SQL are refused, and read-only ones still run | PASS | exit code 0 · Ran 3 tests in 0.012s · OK | Nagesh Naik |  |
| TC-102 | Saved output and the ledger mask passwords, tokens and keys, and leave ordinary text alone | PASS | exit code 0 · Ran 4 tests in 0.288s · OK | Nagesh Naik |  |
| TC-103 | The same failure with nothing changed ends the turn, a call cap tells the agent to stop, and a token budget only warns | PASS | exit code 0 · Ran 7 tests in 11.055s · OK | Nagesh Naik |  |
| TC-104 | Another skill is used only when it's named or tested; otherwise Exhibit's guide | PASS | exit code 0 · Ran 4 tests in 1.253s · OK | Nagesh Naik |  |
| TC-105 | exhibit.py ci passes valid evidence and fails missing, invalid or stale evidence | PASS | exit code 0 · Ran 5 tests in 13.244s · OK | Nagesh Naik |  |
| TC-106 | The evals are valid, and the value formula works from a file of timings | PASS | exit code 0 · Ran 4 tests in 0.009s · OK | Nagesh Naik |  |
| TC-107 | The benchmark grades right and wrong answers correctly, without a model | PASS | exit code 0 · Ran 5 tests in 20.340s · OK | Nagesh Naik |  |
