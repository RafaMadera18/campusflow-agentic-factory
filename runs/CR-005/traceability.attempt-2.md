# Traceability: CR-005

Built from the evidence of this run by `factory_app/traceability.py`. A test is listed when its name, docstring or an inner comment cites the acceptance criterion; the verification evidence says whether the suite passed, not which test covered what.

## Acceptance criteria

The Change Request lists no `AC-...:` criteria, so nothing can be traced.

## Tasks of the plan

| Task | Criteria | Declared files | Files changed |
|---|---|---|---|
| TASK-01 Implement configurable priority users, waitlist priority ordering, and priority-aware promotion on cancellation. | AC-CR005.1, AC-CR005.2, AC-CR005.3, AC-CR005.4, AC-CR005.5 | `campusflow/service.py`, `campusflow/repository.py`, `tests/product/test_cr005.py` | `campusflow/repository.py`<br>`campusflow/service.py`<br>`tests/product/test_cr005.py` |

## Changed files

- product: `campusflow/repository.py`
- product: `campusflow/service.py`
- tests: `tests/product/test_cr005.py`
- tests: `tests/product/test_cr005_strengthened.py`

## Findings and human decisions

No findings were reported.

## Scanners

| Scanner | Result |
|---|---|
| semgrep | SKIPPED |
| pip-audit | PASS |
| secret-scan | PASS |
