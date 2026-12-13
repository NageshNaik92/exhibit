# Exhibit checks

Everything here should always be true. Run the commands from the repo root.

Needs: Python 3.8+, Git and the Claude Code CLI

## Whole plugin

| Criterion | Command | Pass when | Added by |
|-----------|---------|-----------|----------|
| All unit tests pass | `python -m unittest discover -s tests -v` | exit code 0, no failures | Nagesh Naik, 2026-12-13 |
| The plugin passes strict validation | `claude plugin validate . --strict` | output ends with "Validation passed" | Nagesh Naik, 2026-12-13 |

## Skill text

| Criterion | Command | Pass when | Added by |
|-----------|---------|-----------|----------|
| SKILL.md is 200 lines or fewer | `python -m unittest -v tests.test_skill_files.SkillTest.test_body_is_short` | exit code 0 | Nagesh Naik, 2026-12-13 |
| A tagged criterion still matches the spec's pattern | `python -m unittest -v tests.test_skill_files.TemplateTest tests.test_skill_files.ReferenceTest.test_keep_tag_is_only_used_in_criteria` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Examples list UNVERIFIED rows as #number plus a description | `python -m unittest -v tests.test_skill_files.ReferenceTest.test_example_tables_follow_the_rules` | exit code 0 | Nagesh Naik, 2026-12-13 |
| No skill file uses the old "Check by hand" label | `python -m unittest -v tests.test_skill_files.NamingTest.test_old_follow_up_label_is_gone` | exit code 0 | Nagesh Naik, 2026-12-13 |

## Names

| Criterion | Command | Pass when | Added by |
|-----------|---------|-----------|----------|
| CRITERIA.md and EVIDENCE.md templates have a By: line | `python -m unittest -v tests.test_skill_files.NamingTest.test_every_template_records_who_did_it` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Name sources are in the same order in the skill and the format guide | `python -m unittest -v tests.test_skill_files.NamingTest.test_name_sources_are_in_the_same_order_everywhere` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Only three source labels are allowed | `python -m unittest -v tests.test_skill_files.NamingTest.test_only_three_source_labels_are_allowed` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Example folder names match the spec's pattern | `python -m unittest -v tests.test_skill_files.NamingTest.test_example_folder_names_match_the_pattern` | exit code 0 | Nagesh Naik, 2026-12-13 |

## Sharing

| Criterion | Command | Pass when | Added by |
|-----------|---------|-----------|----------|
| By default Git offers only the combined checks | `python -m unittest -v tests.test_skill_files.SharingTest.test_shares_only_the_combined_checks` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Deleting the marked lines also offers the task folders, but never the ledger | `python -m unittest -v tests.test_skill_files.SharingTest.test_deleting_the_marked_lines_shares_the_task_folders` | exit code 0 | Nagesh Naik, 2026-12-13 |
| No skill file describes a CHECKS.md inside a task folder | `python -m unittest -v tests.test_skill_files.NamingTest.test_checks_file_is_never_inside_a_task_folder` | exit code 0 | Nagesh Naik, 2026-12-13 |

## Evidence core

| Criterion | Command | Pass when | Added by |
|-----------|---------|-----------|----------|
| The fingerprint ignores files under .evidence/ | `python -m unittest -v tests.test_fingerprint.GitFingerprintTest.test_evidence_files_are_ignored tests.test_fingerprint.GitFingerprintTest.test_tracked_evidence_files_are_ignored` | exit code 0 | Nagesh Naik, 2026-12-13 |
| The fingerprint changes with any tracked, staged, deleted, binary or untracked change | `python -m unittest -v tests.test_fingerprint.GitFingerprintTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| The fingerprint works outside Git, and is UNAVAILABLE if Git fails | `python -m unittest -v tests.test_fingerprint.PlainFolderTest tests.test_fingerprint.GitFailureTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Criteria are parsed with their [keep] flags and Changed: lines | `python -m unittest -v tests.test_evidence_parse.CriteriaTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| validate reports exactly the known problems in every fixture | `python -m unittest -v tests.test_evidence_parse.ValidateTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| The skill's worked examples agree with their verdicts | `python -m unittest -v tests.test_evidence_parse.EvidenceTest.test_skill_examples_agree_with_their_verdicts` | exit code 0 | Nagesh Naik, 2026-12-13 |
| Task folders are listed newest first | `python -m unittest -v tests.test_paths` | exit code 0 | Nagesh Naik, 2026-12-13 |
| The report shows the fingerprint status, and the PR report has a summary, table and proof files | `python -m unittest -v tests.test_report.RenderTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| The fingerprint, report and validate commands behave as specified | `python -m unittest -v tests.test_report.CliTest` | exit code 0 | Nagesh Naik, 2026-12-13 |
| scripts/ imports only the standard library | `python scripts/check_stdlib.py` | exit code 0 | Nagesh Naik, 2026-12-13 |
