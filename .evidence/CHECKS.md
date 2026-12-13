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
