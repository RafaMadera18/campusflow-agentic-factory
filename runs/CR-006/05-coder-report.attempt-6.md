CODER REPORT:

- **Files changed**:
  - `campusflow/repository.py`: Added `commit=True` parameter to `update_event` to support transactional composition.
  - `campusflow/service.py`: Implemented validation rejecting capacity reduction below active registrations with `InvalidEventError`, and automated transactional promotion of waitlisted users (priority users first, then FIFO arrival order) when capacity is raised.
  - `campusflow/api.py`: Configured reading of `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` environment variables at startup and passed them into `CampusFlowService`.
  - `tests/product/test_cr006.py`: Added comprehensive product tests covering all acceptance criteria (AC-CR006.1 through AC-CR006.5), including capacity raising with priority/FIFO promotion, capacity lowering rejection, startup env var configuration, atomic rollback on mid-promotion failure, and regression testing across CR-001 through CR-005.

- **How the plan maps to the changes**:
  - All tasks (TASK-01, TASK-02, TASK-03) and Tech Lead / amendment conditions were fully implemented, addressing event capacity modifications, transactional atomicity, environment-based administrator/priority user loading, and clean Ruff-compliant imports.

- **Things a human must decide**:
  - Final release sign-off and approval of CR-006.