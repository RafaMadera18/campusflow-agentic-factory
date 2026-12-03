## CODER REPORT

- **Files changed / created**:
  - `campusflow/repository.py` — Updated `update_event` to accept an optional `commit: bool = True` parameter supporting transactional wrapping.
  - `campusflow/service.py` — Implemented atomic capacity modifications with waitlisted promotion (reusing priority user & FIFO selection rules) and validation rejecting capacity reduction below active registration count.
  - `campusflow/api.py` — Configured `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` environment variable parsing upon startup.
  - `tests/product/test_cr006.py` — Added complete test suite covering AC-CR006.1 through AC-CR006.5, including transactional rollback / atomic failure simulation tests and regression checks.
- **How the plan maps to changes**:
  - Task 1 (AC-CR006.1, AC-CR006.2, AC-CR006.4): Implemented in `service.py` and `repository.py`.
  - Task 2 (AC-CR006.3): Implemented in `api.py`.
  - Task 3 (AC-CR006.5): Implemented in `tests/product/test_cr006.py`.
- **Decisions for human review**:
  - None required; all acceptance criteria, tech lead conditions, and amendments have been strictly satisfied.