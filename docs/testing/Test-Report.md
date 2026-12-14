# Test report

<!-- Built by Exhibit. Edit the .csv files or Test-Cases.xlsx instead. -->

- **Requirements:** 8 active, 7 fully passing
- **Test cases:** 35 active: 33 passing, 0 failing, 2 not run
- **Test rounds:** 1 recorded
- **Latest round:** 2026-12-14 14:09, by Nagesh Naik, version e2b7c6a-dirty: 33 passed, 0 failed, 2 not run

## Requirements

| ID | Requirement | Test cases | Current status |
|---|---|---|---|
| REQ-001 | Exhibit installs and works as a plugin | TC-001, TC-002 | PASS |
| REQ-002 | The skill tells the agent to set criteria first and prove each one | TC-003, TC-004, TC-005, TC-006, TC-036 | PASS |
| REQ-003 | Every task records who did it | TC-007, TC-008, TC-009, TC-010 | PASS |
| REQ-004 | Only what the team needs is shared through Git; raw working files stay private | TC-011, TC-012 | PASS |
| REQ-005 | Evidence can be checked against the rules and against the current code | TC-014, TC-015, TC-016, TC-017, TC-018, TC-019, TC-020, TC-021, TC-022, TC-023, TC-035 | PASS |
| REQ-006 | One workbook holds the requirements, test cases and test rounds, and stays up to date with the code | TC-024, TC-025, TC-026, TC-027, TC-028, TC-036 | PASS |
| REQ-007 | People can read and update the test documents with or without Excel, on Windows, macOS and Linux | TC-026, TC-029, TC-030, TC-032, TC-033, TC-034 | PARTLY TESTED |
| REQ-008 | Two people can update the test documents on different branches | TC-031 | PASS |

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

## Test rounds

| Round | Who | Version tested | Scope | Passed | Failed | Not run | Outcome |
|---|---|---|---|---|---|---|---|
| 20261214-1409-nagesh-naik | Nagesh Naik | e2b7c6a-dirty | Full | 33 | 0 | 2 | INCOMPLETE |

## Results of the latest round

| Test case | What it checks | Result | Actual result | Tester | Notes |
|---|---|---|---|---|---|
| TC-001 | All unit tests pass | PASS | exit code 0 · Ran 137 tests in 56.230s · OK (skipped=2) | Nagesh Naik |  |
| TC-002 | The plugin passes strict validation | PASS | exit code 0 · The directory also runs a safety scan and a policy review that this command does not. · ✔ Validation passed | Nagesh Naik |  |
| TC-003 | SKILL.md is 200 lines or fewer | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-004 | A tagged criterion still matches the spec's pattern | PASS | exit code 0 · Ran 4 tests in 0.004s · OK | Nagesh Naik |  |
| TC-005 | Examples list UNVERIFIED rows as #number plus a description | PASS | exit code 0 · Ran 1 test in 0.004s · OK | Nagesh Naik |  |
| TC-006 | No skill file uses the old "Check by hand" label | PASS | exit code 0 · Ran 1 test in 0.005s · OK | Nagesh Naik |  |
| TC-007 | CRITERIA.md and EVIDENCE.md templates have a By: line | PASS | exit code 0 · Ran 1 test in 0.002s · OK | Nagesh Naik |  |
| TC-008 | Name sources are in the same order in the skill and the format guide | PASS | exit code 0 · Ran 1 test in 0.002s · OK | Nagesh Naik |  |
| TC-009 | Only three source labels are allowed | PASS | exit code 0 · Ran 1 test in 0.002s · OK | Nagesh Naik |  |
| TC-010 | Example folder names match the spec's pattern | PASS | exit code 0 · Ran 1 test in 0.001s · OK | Nagesh Naik |  |
| TC-011 | By default Git offers none of the private working notes | PASS | exit code 0 · Ran 1 test in 0.224s · OK | Nagesh Naik |  |
| TC-012 | Deleting the marked lines shares the task folders, but never the raw logs | PASS | exit code 0 · Ran 1 test in 0.195s · OK | Nagesh Naik |  |
| TC-014 | The fingerprint ignores .evidence/ and docs/testing/ | PASS | exit code 0 · Ran 3 tests in 3.872s · OK | Nagesh Naik |  |
| TC-015 | The fingerprint changes with any tracked, staged, deleted, binary or untracked change | PASS | exit code 0 · Ran 13 tests in 16.661s · OK | Nagesh Naik |  |
| TC-016 | The fingerprint works outside Git, and is UNAVAILABLE if Git fails | PASS | exit code 0 · Ran 5 tests in 0.533s · OK | Nagesh Naik |  |
| TC-017 | Criteria are parsed with their [keep] flags and Changed: lines | PASS | exit code 0 · Ran 2 tests in 0.018s · OK | Nagesh Naik |  |
| TC-018 | validate reports exactly the known problems in every fixture | PASS | exit code 0 · Ran 4 tests in 0.131s · OK | Nagesh Naik |  |
| TC-019 | The skill's worked examples agree with their verdicts | PASS | exit code 0 · Ran 1 test in 0.024s · OK | Nagesh Naik |  |
| TC-020 | Task folders are listed newest first | PASS | exit code 0 · Ran 7 tests in 0.565s · OK | Nagesh Naik |  |
| TC-021 | The report shows the fingerprint status, and the PR report has a summary, table and proof files | PASS | exit code 0 · Ran 7 tests in 7.610s · OK | Nagesh Naik |  |
| TC-022 | The fingerprint, report and validate commands behave as specified | PASS | exit code 0 · Ran 5 tests in 7.535s · OK | Nagesh Naik |  |
| TC-023 | scripts/ imports only the standard library | PASS | exit code 0 · scripts/ uses only the standard library. | Nagesh Naik |  |
| TC-024 | Setting up docs/testing/ twice changes nothing | PASS | exit code 0 · Ran 3 tests in 1.659s · OK | Nagesh Naik |  |
| TC-025 | The same text files always build the same workbook, and an up-to-date one isn't rewritten | PASS | exit code 0 · Ran 5 tests in 0.617s · OK | Nagesh Naik |  |
| TC-026 | Changes made in the workbook are read back, and conflicting changes stop the build | PASS | exit code 0 · Ran 11 tests in 1.469s · OK | Nagesh Naik |  |
| TC-027 | docs check reports broken links, repeated IDs, missing tests and an out-of-date workbook | PASS | exit code 0 · Ran 5 tests in 0.725s · OK | Nagesh Naik |  |
| TC-028 | A round records real results; missing tools and manual cases are NOT RUN | PASS | exit code 0 · Ran 13 tests in 21.178s · OK | Nagesh Naik |  |
| TC-029 | Workbooks saved by other apps can be read | PASS | exit code 0 · Ran 10 tests in 0.021s · OK | Nagesh Naik |  |
| TC-030 | Manual results can be recorded, and everything read, without a spreadsheet app | PASS | exit code 0 · Ran 4 tests in 1.179s · OK | Nagesh Naik |  |
| TC-031 | Branches that each add a test case and a round merge without conflicts | PASS | exit code 0 · Ran 1 test in 2.510s · OK | Nagesh Naik |  |
| TC-032 | Excel opens the workbook, and results entered there are read back | PASS | Excel 16 on Windows 11, driven by a script on a copy: opened normally, and a typed result reached the round file | Claude for Nagesh Naik |  |
| TC-033 | LibreOffice opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-034 | Numbers opens the workbook, and results entered there are read back | NOT RUN |  |  |  |
| TC-035 | Committing the same files doesn't change the fingerprint | PASS | exit code 0 · Ran 1 test in 2.338s · OK | Nagesh Naik |  |
| TC-036 | The workbook guide's example rows and commands are valid | PASS | exit code 0 · Ran 3 tests in 0.009s · OK | Nagesh Naik |  |
