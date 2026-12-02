# Traceability: CR-001

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR001.1 | below capacity remains active. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/factory/test_evidence_runner.py::test_consolidation_writes_the_artifacts_and_opens_the_release_gate`<br>`tests/factory/test_evidence_runner.py::test_the_traceability_is_real_not_a_template`<br>`tests/factory/test_evidence_runner.py::test_an_untested_criterion_makes_the_recommendation_not_ready`<br>`tests/factory/test_evidence_runner.py::test_the_summary_shows_caveats_and_risks_the_release_manager_must_weigh`<br>`tests/factory/test_evidence_runner.py::test_a_failed_verification_is_a_blocker`<br>`tests/factory/test_evidence_runner.py::test_the_release_manager_decides_even_against_the_recommendation`<br>`tests/factory/test_evidence_runner.py::test_the_summary_shows_what_context_each_agent_was_given`<br>`tests/factory/test_evidence_runner.py::test_a_run_without_a_manifest_has_no_context_section`<br>`tests/factory/test_full_cycle.py::test_the_evidence_package_is_complete_and_traceable`<br>`tests/factory/test_tasks.py::test_task_lines_are_read_with_their_criteria_and_files`<br>`tests/factory/test_tasks.py::test_a_bad_task_line_is_reported_and_skipped_not_fatal`<br>`tests/factory/test_tasks.py::test_a_repeated_task_id_is_reported_and_the_first_one_wins`<br>`tests/factory/test_tasks.py::test_the_planning_runner_saves_the_tasks_of_the_plan`<br>`tests/factory/test_traceability.py::test_acceptance_criteria_are_read_from_the_change_request_without_duplicates`<br>`tests/factory/test_traceability.py::test_tests_are_found_by_name_docstring_or_comment`<br>`tests/factory/test_traceability.py::test_ac_cr001_1_does_not_match_ac_cr001_10`<br>`tests/factory/test_traceability.py::test_the_report_links_each_criterion_to_its_tests_and_findings`<br>`tests/factory/test_traceability.py::test_an_untested_criterion_is_reported_never_hidden`<br>`tests/factory/test_traceability.py::test_each_criterion_is_linked_to_its_tasks_and_the_code_they_changed`<br>`tests/factory/test_traceability.py::test_the_markdown_shows_tasks_code_and_unplanned_files`<br>`tests/product/test_cr001.py::test_ac_cr001_1_below_capacity_remains_active`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_1_below_capacity_remains_active`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_1_below_capacity_remains_active` | - |
| AC-CR001.2 | full event -> WAITLISTED. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/factory/test_contracts.py::test_the_coder_is_told_to_cite_acceptance_criteria_in_test_names`<br>`tests/factory/test_evidence_runner.py::test_consolidation_writes_the_artifacts_and_opens_the_release_gate`<br>`tests/factory/test_evidence_runner.py::test_the_traceability_is_real_not_a_template`<br>`tests/factory/test_evidence_runner.py::test_an_untested_criterion_makes_the_recommendation_not_ready`<br>`tests/factory/test_evidence_runner.py::test_the_summary_shows_caveats_and_risks_the_release_manager_must_weigh`<br>`tests/factory/test_evidence_runner.py::test_a_failed_verification_is_a_blocker`<br>`tests/factory/test_evidence_runner.py::test_the_summary_shows_what_context_each_agent_was_given`<br>`tests/factory/test_evidence_runner.py::test_a_run_without_a_manifest_has_no_context_section`<br>`tests/factory/test_tasks.py::test_task_lines_are_read_with_their_criteria_and_files`<br>`tests/factory/test_tasks.py::test_a_repeated_task_id_is_reported_and_the_first_one_wins`<br>`tests/factory/test_traceability.py::test_acceptance_criteria_are_read_from_the_change_request_without_duplicates`<br>`tests/factory/test_traceability.py::test_tests_are_found_by_name_docstring_or_comment`<br>`tests/factory/test_traceability.py::test_the_report_links_each_criterion_to_its_tests_and_findings`<br>`tests/factory/test_traceability.py::test_an_untested_criterion_is_reported_never_hidden`<br>`tests/factory/test_traceability.py::test_each_criterion_is_linked_to_its_tasks_and_the_code_they_changed`<br>`tests/product/test_cr001.py::test_ac_cr001_2_full_event_waitlisted`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_2_full_event_waitlisted`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_2_full_event_waitlisted` | - |
| AC-CR001.3 | waitlist is FIFO. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/factory/test_traceability.py::test_acceptance_criteria_are_read_from_the_change_request_without_duplicates`<br>`tests/factory/test_traceability.py::test_tests_are_found_by_name_docstring_or_comment`<br>`tests/factory/test_traceability.py::test_an_untested_criterion_is_reported_never_hidden`<br>`tests/factory/test_traceability.py::test_each_criterion_is_linked_to_its_tasks_and_the_code_they_changed`<br>`tests/product/test_cr001.py::test_ac_cr001_3_waitlist_is_fifo`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_3_waitlist_is_fifo`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_3_waitlist_is_fifo` | - |
| AC-CR001.4 | cancellation promotes first waiting user. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/factory/test_traceability.py::test_blockers_make_the_recommendation_not_ready`<br>`tests/product/test_cr001.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user` | - |
| AC-CR001.5 | baseline event/list behavior does not regress. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/product/test_cr001.py::test_ac_cr001_5_baseline_behavior_regression_protection`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_5_baseline_regression_protection`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_5_baseline_behavior_regression_protection` | - |

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Update domain, repository schema and methods, service registration and cancellation promotion logic, and API models for waitlist support. | AC-CR001.1, AC-CR001.2, AC-CR001.3, AC-CR001.4, AC-CR001.5 | `campusflow/domain.py`, `campusflow/repository.py`, `campusflow/service.py`, `campusflow/api.py` | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` |
| TASK-02 Add deterministic product tests covering below capacity, full event waitlisting, FIFO waitlist order, cancellation promotion, and regression protection. | AC-CR001.1, AC-CR001.2, AC-CR001.3, AC-CR001.4, AC-CR001.5 | `tests/product/test_service.py`, `tests/product/test_cr001.py` | `tests/product/test_cr001.py`<br>`tests/product/test_service.py` |

## Changed files

- product: `campusflow/api.py`
- product: `campusflow/domain.py`
- product: `campusflow/repository.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr001.py`
- tests: `tests/product/test_cr001_analyst_strengthening.py`
- tests: `tests/product/test_cr001_strengthened.py`
- tests: `tests/product/test_service.py`

## Findings and human decisions

| ID | Source | Severity | Title | Human decision | Resolution |
|---|---|---|---|---|---|
| HF-01 | human | MUST_FIX | Cancelar y promover no es atomico | ACCEPTED | RESOLVED |

## Scanners

| Scanner | Result |
|---|---|
| semgrep | SKIPPED |
| pip-audit | PASS |
| secret-scan | PASS |
