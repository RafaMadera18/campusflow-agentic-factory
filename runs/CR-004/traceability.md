# Traceability: CR-004

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

| AC | Criterion | Tasks | Code | Tests | Findings |
|---|---|---|---|---|---|
| AC-CR004.1 | unknown event is rejected. | TASK-01 | `campusflow/api.py`<br>`campusflow/service.py` | `tests/product/test_cr004_csv_export.py::test_ac_cr004_1_unknown_event_rejected`<br>`tests/product/test_cr004_csv_export.py::test_ac_cr004_1_event_not_found_before_authorization` | - |
| AC-CR004.2 | header + one row per active registration. | TASK-01 | `campusflow/api.py`<br>`campusflow/service.py` | `tests/product/test_cr004_csv_export.py::test_ac_cr004_2_header_plus_active_registrations` | - |
| AC-CR004.3 | fields are correctly CSV-escaped. | TASK-01 | `campusflow/api.py`<br>`campusflow/service.py` | `tests/product/test_cr004_csv_export.py::test_ac_cr004_3_csv_escaping_and_formula_neutralization` | - |
| AC-CR004.4 | automated tests exist. | - | - | `tests/product/test_cr004_csv_export.py::test_ac_cr004_4_authorization_rules` | - |

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Implement CSV export service method, API endpoint with 404 handling for unknown events, header + active rows formatting, CSV escaping, and automated test suite. | AC-CR004.1, AC-CR004.2, AC-CR004.3 | `campusflow/service.py`, `campusflow/api.py`, `tests/product/test_cr004_csv_export.py` | `campusflow/api.py`<br>`campusflow/service.py`<br>`tests/product/test_cr004_csv_export.py` |

## Changed files

- product: `campusflow/api.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr004_csv_export.py`

## Findings and human decisions

No findings were reported.

## Scanners

| Scanner | Result |
|---|---|
| semgrep | PASS |
| pip-audit | PASS |
| secret-scan | PASS |
