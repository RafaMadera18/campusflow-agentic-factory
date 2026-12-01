# Traceability: CR-003

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR003.1 | first registration succeeds. | TASK-01 | `campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr003_extra.py::test_ac_cr003_1_first_registration_succeeds`<br>`tests/product/test_known_gaps.py::test_duplicate_registration_is_rejected` | - |
| AC-CR003.2 | duplicate registration is rejected clearly. | TASK-01 | `campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr003_extra.py::test_ac_cr003_2_duplicate_registration_is_rejected`<br>`tests/product/test_known_gaps.py::test_duplicate_registration_is_rejected` | - |
| AC-CR003.3 | different users can still register. | TASK-01 | `campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr003_extra.py::test_ac_cr003_3_different_users_can_register`<br>`tests/product/test_known_gaps.py::test_duplicate_registration_is_rejected` | - |
| AC-CR003.4 | regression test demonstrates the defect is fixed. | TASK-01 | `campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_known_gaps.py::test_duplicate_registration_is_rejected` | - |

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Implement duplicate registration check and exception, and ensure regression tests pass. | AC-CR003.1, AC-CR003.2, AC-CR003.3, AC-CR003.4 | `campusflow/errors.py`, `campusflow/service.py`, `tests/product/test_known_gaps.py`, `tests/product/test_service.py` | `campusflow/errors.py`<br>`campusflow/service.py`<br>`tests/product/test_known_gaps.py` |

Changed product files no task declares (flagged as SCOPE findings):
- `campusflow/api.py`
- `campusflow/repository.py`

## Changed files

- product: `campusflow/api.py`
- product: `campusflow/errors.py`
- product: `campusflow/repository.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr003_extra.py`
- tests: `tests/product/test_known_gaps.py`

## Findings and human decisions

| ID | Source | Severity | Title | Human decision | Resolution |
|---|---|---|---|---|---|
| SCOPE-01 | scope | SHOULD_FIX | campusflow/api.py changed but no task in the plan declares it | REJECTED | - |
| SCOPE-02 | scope | SHOULD_FIX | campusflow/repository.py changed but no task in the plan declares it | REJECTED | - |

## Scanners

| Scanner | Result |
|---|---|
| semgrep | SKIPPED |
| pip-audit | PASS |
| secret-scan | PASS |
