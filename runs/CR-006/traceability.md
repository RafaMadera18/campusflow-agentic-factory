# Traceability: CR-006

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR006.1 | when the capacity of an event is raised, waitlisted users are promoted until the | TASK-01 | `campusflow/service.py` | `tests/product/test_cr006.py::test_ac_cr006_1_raising_capacity_promotes_waitlisted_users`<br>`tests/product/test_cr006.py::test_ac_cr006_1_arrival_order_fifo_when_no_priority` | - |
| AC-CR006.2 | the capacity of an event cannot be lowered below its number of active | TASK-01 | `campusflow/service.py` | `tests/product/test_cr006.py::test_ac_cr006_2_lowering_capacity_below_active_registrations_is_rejected` | - |
| AC-CR006.3 | the administrators and the priority users are read from the environment when the | TASK-02 | `campusflow/api.py` | `tests/product/test_cr006.py::test_ac_cr006_3_environment_variables_admins_and_priority_users` | - |
| AC-CR006.4 | the promotion of AC-CR006.1 and the capacity change happen together or not at all. | TASK-01 | `campusflow/service.py` | `tests/product/test_cr006.py::test_ac_cr006_4_atomic_capacity_raise_and_promotion` | - |
| AC-CR006.5 | automated tests exist and the behavior of CR-001 to CR-005 does not regress. | TASK-03 | - | `tests/product/test_cr006.py::test_ac_cr006_5_regression_cr001_to_cr005` | - |

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Implement capacity modification logic with atomic waitlisted promotions and capacity-lowering validation | AC-CR006.1, AC-CR006.2, AC-CR006.4 | `campusflow/service.py`, `campusflow/errors.py` | `campusflow/service.py` |
| TASK-02 Read CAMPUSFLOW_ADMINS and CAMPUSFLOW_PRIORITY_USERS from environment variables at application startup | AC-CR006.3 | `campusflow/api.py` | `campusflow/api.py` |
| TASK-03 Add comprehensive product test suite for CR-006 and verify no regression across CR-001 to CR-005 | AC-CR006.5 | `tests/product/test_cr006.py` | `tests/product/test_cr006.py` |

Files added to the scope by the Tech Lead when approving the plan:
- `campusflow/repository.py`

## Changed files

- product: `campusflow/api.py`
- product: `campusflow/repository.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr006.py`

## Findings and human decisions

No findings were reported.

## Scanners

| Scanner | Result |
|---|---|
| semgrep | SKIPPED |
| pip-audit | PASS |
| secret-scan | PASS |
