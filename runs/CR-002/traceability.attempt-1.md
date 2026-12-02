# Traceability: CR-002

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR002.1 | owner can modify own event. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr002_analyst_strengthening.py::test_ac_cr002_1_owner_can_modify_own_event_comprehensive`<br>`tests/product/test_cr002_extra.py::test_ac_cr002_1_boundary_partial_update_owner`<br>`tests/product/test_service.py::test_ac_cr002_1_owner_can_modify_own_event` | - |
| AC-CR002.2 | administrator can modify any event. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr002_analyst_strengthening.py::test_ac_cr002_2_administrator_can_modify_any_event_comprehensive`<br>`tests/product/test_cr002_extra.py::test_ac_cr002_2_boundary_multiple_admins_and_empty_admins_default`<br>`tests/product/test_service.py::test_ac_cr002_2_administrator_can_modify_any_event` | - |
| AC-CR002.3 | another normal user receives clear authorization failure. | TASK-01, TASK-02 | `campusflow/api.py`<br>`campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr002_analyst_strengthening.py::test_ac_cr002_3_another_normal_user_authorization_failure`<br>`tests/product/test_cr002_extra.py::test_ac_cr002_3_negative_empty_actor_id_and_non_existent_user`<br>`tests/product/test_service.py::test_ac_cr002_3_another_normal_user_receives_clear_authorization_failure` | - |
| AC-CR002.4 | authorization is enforced in Service, not only API. | TASK-01 | `campusflow/errors.py`<br>`campusflow/service.py` | `tests/product/test_cr002_analyst_strengthening.py::test_ac_cr002_4_authorization_and_validation_enforced_in_service`<br>`tests/product/test_cr002_extra.py::test_ac_cr002_4_service_enforces_event_existence_before_authorization`<br>`tests/product/test_service.py::test_ac_cr002_4_authorization_is_enforced_in_service_not_only_api` | - |

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Implement authorization check and service method for modifying events enforcing owner or admin rule | AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4 | `campusflow/errors.py`, `campusflow/service.py`, `tests/product/test_service.py` | `campusflow/errors.py`<br>`campusflow/service.py`<br>`tests/product/test_service.py` |
| TASK-02 Expose event modification API endpoint mapping authorization failure to HTTP response | AC-CR002.1, AC-CR002.2, AC-CR002.3 | `campusflow/api.py`, `tests/product/test_service.py` | `campusflow/api.py`<br>`tests/product/test_service.py` |

Files added to the scope by the Tech Lead when approving the plan:
- `campusflow/repository.py`

## Changed files

- product: `campusflow/api.py`
- product: `campusflow/errors.py`
- product: `campusflow/repository.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr002_analyst_strengthening.py`
- tests: `tests/product/test_cr002_api.py`
- tests: `tests/product/test_cr002_extra.py`
- tests: `tests/product/test_service.py`

## Findings and human decisions

No findings were reported.

## Scanners

| Scanner | Result |
|---|---|
| semgrep | SKIPPED |
| pip-audit | PASS |
| secret-scan | PASS |
