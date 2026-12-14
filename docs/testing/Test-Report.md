# Test report

<!-- Built by Exhibit. Edit the .csv files or Test-Cases.xlsx instead. -->

- **Requirements:** 12 active, 9 fully passing
- **Test cases:** 54 active: 50 passing, 0 failing, 4 not run
- **Test rounds:** 4 recorded
- **Latest round:** 2026-12-14 21:18, by Nagesh Naik, version d533e66-dirty: 46 passed, 0 failed, 8 not run

## Requirements

| ID | Requirement | Test cases | Current status |
|---|---|---|---|
| REQ-001 | Exhibit installs and works as a plugin | TC-001, TC-002 | PASS |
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

## Test rounds

| Round | Who | Version tested | Scope | Passed | Failed | Not run | Outcome |
|---|---|---|---|---|---|---|---|
| 20261214-2118-nagesh-naik | Nagesh Naik | d533e66-dirty | Full | 46 | 0 | 8 | INCOMPLETE |
| 20261214-2044-nagesh-naik | Nagesh Naik | d533e66-dirty | Full | 48 | 0 | 6 | INCOMPLETE |
| 20261214-1929-nagesh-naik | Nagesh Naik | 4a907e0-dirty | Full | 42 | 0 | 5 | INCOMPLETE |
| 20261214-1409-nagesh-naik | Nagesh Naik | e2b7c6a-dirty | Full | 33 | 0 | 2 | INCOMPLETE |

## Results of the latest round

| Test case | What it checks | Result | Actual result | Tester | Notes |
|---|---|---|---|---|---|
| TC-001 | All unit tests pass | PASS | exit code 0 · Ran 212 tests in 86.701s · OK (skipped=6) | Nagesh Naik |  |
| TC-002 | The plugin passes strict validation | NOT RUN | claude isn't installed on this computer | Nagesh Naik |  |
| TC-003 | SKILL.md is 200 lines or fewer | PASS | exit code 0 · Ran 1 test in 0.000s · OK | Nagesh Naik |  |
| TC-004 | A tagged criterion still matches the spec's pattern | PASS | exit code 0 · Ran 4 tests in 0.002s · OK | Nagesh Naik |  |
| TC-005 | Examples list UNVERIFIED rows as #number plus a description | PASS | exit code 0 · Ran 1 test in 0.003s · OK | Nagesh Naik |  |
| TC-006 | No skill file uses the old "Check by hand" label | PASS | exit code 0 · Ran 1 test in 0.003s · OK | Nagesh Naik |  |
| TC-007 | CRITERIA.md and EVIDENCE.md templates have a By: line | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-008 | Name sources are in the same order in the skill and the format guide | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-009 | Only three source labels are allowed | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-010 | Example folder names match the spec's pattern | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-011 | By default Git offers none of the private working notes | PASS | exit code 0 · Ran 1 test in 0.132s · OK | Nagesh Naik |  |
| TC-012 | Deleting the marked lines shares the task folders, but never the raw logs | PASS | exit code 0 · Ran 1 test in 0.120s · OK | Nagesh Naik |  |
| TC-014 | The fingerprint ignores .evidence/ and docs/testing/ | PASS | exit code 0 · Ran 3 tests in 2.857s · OK | Nagesh Naik |  |
| TC-015 | The fingerprint changes with any tracked, staged, deleted, binary or untracked change | PASS | exit code 0 · Ran 13 tests in 13.460s · OK | Nagesh Naik |  |
| TC-016 | The fingerprint works outside Git, and is UNAVAILABLE if Git fails | PASS | exit code 0 · Ran 5 tests in 0.443s · OK | Nagesh Naik |  |
| TC-017 | Criteria are parsed with their [keep] flags and Changed: lines | PASS | exit code 0 · Ran 2 tests in 0.008s · OK | Nagesh Naik |  |
| TC-018 | validate reports exactly the known problems in every fixture | PASS | exit code 0 · Ran 4 tests in 0.057s · OK | Nagesh Naik |  |
| TC-019 | The skill's worked examples agree with their verdicts | PASS | exit code 0 · Ran 1 test in 0.013s · OK | Nagesh Naik |  |
| TC-020 | Task folders are listed newest first | PASS | exit code 0 · Ran 7 tests in 0.398s · OK | Nagesh Naik |  |
| TC-021 | The report shows the fingerprint status, and the PR report has a summary, table and proof files | PASS | exit code 0 · Ran 7 tests in 5.959s · OK | Nagesh Naik |  |
| TC-022 | The fingerprint, report and validate commands behave as specified | PASS | exit code 0 · Ran 5 tests in 5.885s · OK | Nagesh Naik |  |
| TC-023 | scripts/ imports only the standard library | PASS | exit code 0 · scripts/ uses only the standard library. | Nagesh Naik |  |
| TC-024 | Setting up docs/testing/ twice changes nothing | PASS | exit code 0 · Ran 3 tests in 0.811s · OK | Nagesh Naik |  |
| TC-025 | The same text files always build the same workbook, and an up-to-date one isn't rewritten | PASS | exit code 0 · Ran 5 tests in 0.359s · OK | Nagesh Naik |  |
| TC-026 | Changes made in the workbook are read back, and conflicting changes stop the build | PASS | exit code 0 · Ran 11 tests in 0.931s · OK | Nagesh Naik |  |
| TC-027 | docs check reports broken links, repeated IDs, missing tests and an out-of-date workbook | PASS | exit code 0 · Ran 5 tests in 0.465s · OK | Nagesh Naik |  |
| TC-028 | A round records real results; missing tools and manual cases are NOT RUN | PASS | exit code 0 · Ran 13 tests in 17.154s · OK | Nagesh Naik |  |
| TC-029 | Workbooks saved by other apps can be read | PASS | exit code 0 · Ran 10 tests in 0.018s · OK | Nagesh Naik |  |
| TC-030 | Manual results can be recorded, and everything read, without a spreadsheet app | PASS | exit code 0 · Ran 4 tests in 0.629s · OK | Nagesh Naik |  |
| TC-031 | Branches that each add a test case and a round merge without conflicts | PASS | exit code 0 · Ran 1 test in 1.863s · OK | Nagesh Naik |  |
| TC-032 | Excel opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-033 | LibreOffice opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-034 | Numbers opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-035 | Committing the same files doesn't change the fingerprint | PASS | exit code 0 · Ran 1 test in 1.723s · OK | Nagesh Naik |  |
| TC-036 | The workbook guide's example rows and commands are valid | PASS | exit code 0 · Ran 3 tests in 0.005s · OK | Nagesh Naik |  |
| TC-037 | exhibit.py shot takes a desktop, phone or whole-page picture, and can click and wait first | PASS | exit code 0 · Ran 6 tests in 25.088s · OK | Nagesh Naik |  |
| TC-038 | With no browser, shot says so and saves nothing | PASS | exit code 0 · Ran 1 test in 0.185s · OK | Nagesh Naik |  |
| TC-039 | The UI guide covers when and how to take screenshots, and the skill links to it | PASS | exit code 0 · Ran 4 tests in 0.006s · OK | Nagesh Naik |  |
| TC-040 | shot.mjs takes a screenshot with Playwright | NOT RUN |  |  |  |
| TC-041 | Headings, lists, tables, code, pictures and links become a valid Word file | PASS | exit code 0 · Ran 6 tests in 0.164s · OK | Nagesh Naik |  |
| TC-042 | Simple Mermaid flowcharts are drawn without overlaps, and others are refused | PASS | exit code 0 · Ran 4 tests in 0.004s · OK | Nagesh Naik |  |
| TC-043 | The same text builds the same Word file, and a file changed by hand is not overwritten | PASS | exit code 0 · Ran 4 tests in 0.178s · OK | Nagesh Naik |  |
| TC-044 | Captured commands show their real output, and edited output is reported | PASS | exit code 0 · Ran 4 tests in 0.328s · OK | Nagesh Naik |  |
| TC-045 | Missing sections, broken links and missing pictures are reported with their line | PASS | exit code 0 · Ran 3 tests in 0.056s · OK | Nagesh Naik |  |
| TC-046 | docs init, build and check cover all three documents and leave the fingerprint alone | PASS | exit code 0 · Ran 3 tests in 3.120s · OK | Nagesh Naik |  |
| TC-047 | Word opens both documents without a repair | NOT RUN |  |  |  |
| TC-048 | LibreOffice opens both Word documents | NOT RUN |  |  |  |
| TC-049 | Commands are recorded with their exit code, output hashes and size, and edited files with their hash | PASS | exit code 0 · Ran 8 tests in 1.875s · OK | Nagesh Naik |  |
| TC-050 | Commands that change files are marked, and read-only ones aren't | PASS | exit code 0 · Ran 3 tests in 0.004s · OK | Nagesh Naik |  |
| TC-051 | The ledger stays out of Git, and lines written at the same time are all kept | PASS | exit code 0 · Ran 5 tests in 6.838s · OK | Nagesh Naik |  |
| TC-052 | The hook works from sh and PowerShell, and any failure is silent | PASS | exit code 0 · Ran 6 tests in 6.370s · OK (skipped=1) | Nagesh Naik |  |
| TC-053 | Only Claude Code is pointed to the hooks | PASS | exit code 0 · Ran 3 tests in 0.001s · OK | Nagesh Naik |  |
| TC-054 | Hook input and answers are handled safely | PASS | exit code 0 · Ran 6 tests in 0.531s · OK | Nagesh Naik |  |
| TC-055 | A live Claude Code session records its commands and edits | NOT RUN |  |  |  |
