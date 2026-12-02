# Traceability: CR-001

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR001.1 | below capacity remains active. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/product/test_cr001.py::test_ac_cr001_1_below_capacity_remains_active`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_1_below_capacity_remains_active`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_1_below_capacity_remains_active` | - |
| AC-CR001.2 | full event -> WAITLISTED. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/product/test_cr001.py::test_ac_cr001_2_full_event_waitlisted`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_2_full_event_waitlisted`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_2_full_event_waitlisted` | - |
| AC-CR001.3 | waitlist is FIFO. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/product/test_cr001.py::test_ac_cr001_3_waitlist_is_fifo`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_3_waitlist_is_fifo`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_3_waitlist_is_fifo` | - |
| AC-CR001.4 | cancellation promotes first waiting user. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/domain.py`<br>`campusflow/repository.py`<br>`campusflow/service.py` | `tests/product/test_cr001.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user`<br>`tests/product/test_cr001_analyst_strengthening.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user`<br>`tests/product/test_cr001_strengthened.py::test_ac_cr001_4_cancellation_promotes_first_waiting_user` | - |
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
