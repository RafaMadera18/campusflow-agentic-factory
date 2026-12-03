CODER REPORT:

- **Files Changed**:
  - `campusflow/repository.py`: Added `commit: bool = True` parameter to `update_event` to support transactional composition.
  - `campusflow/service.py`: Implemented capacity modification logic in `modify_event(...)` enforcing validation against active registrations count, atomic execution within a database transaction context, and promotion of waitlisted users (priority users first, then FIFO arrival order) when capacity is raised.
  - `campusflow/api.py`: Configured application startup to read `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` from environment variables, parsing comma-separated strings into sets passed to `CampusFlowService`.
  - `tests/product/test_cr006.py`: Added comprehensive tests covering AC-CR006.1 through AC-CR006.5 (raising capacity promotions with priority and FIFO, rejection of lowering capacity below active registrations, environment variable configuration, atomicity rollback upon mid-promotion failure, and CR-001 through CR-005 regressions).

- **Mapping to Plan & Tech Lead Conditions**:
  - `update_event` accepts `commit=False` and capacity increase/promotions execute in a single atomic transaction.
  - Promotion selection reuses the exact same priority/arrival-order logic as `cancel()`.
  - Lowering capacity below active registrations raises `InvalidEventError` with a clear message and makes no changes.
  - Environment variables `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` are read at startup.
  - Deterministic tests created under `tests/product/test_cr006.py`, including a test forcing failure midway through promotion to verify atomicity rollback.

- **Human Decision**: None required; all acceptance criteria and Tech Lead conditions are fully satisfied and verified.