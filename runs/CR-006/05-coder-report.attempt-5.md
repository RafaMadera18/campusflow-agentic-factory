CODER REPORT:

- **Files changed**:
  - `campusflow/api.py`: Added initialization logic to read `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` from environment variables, parsed as comma-separated sets of user IDs (empty by default).
  - `campusflow/repository.py`: Added an optional `commit=True` parameter to `update_event` to support transactional updates without immediate committing.
  - `campusflow/service.py`: Implemented capacity modification rules: raising capacity automatically and atomically promotes waitlisted users (priority users first, then FIFO arrival order) until full; lowering capacity below active registrations raises `InvalidEventError` and leaves the event unchanged.
  - `tests/product/test_cr006.py`: Created a comprehensive test suite covering all acceptance criteria (AC-CR006.1 through AC-CR006.5), including atomicity/rollback testing upon simulated promotion failure, capacity lowering rejection, environment configuration at startup, and regression tests.

- **How the plan maps to the changes**:
  - Task 1: Capacity modification logic, transaction wrapping, validation against active count, and waitlisted user promotion reusing cancellation-like priority/FIFO selection.
  - Task 2: Environment variable reading in `api.py`.
  - Task 3: Comprehensive automated product tests in `tests/product/test_cr006.py`.

- **Decisions for human review**:
  - None; all requirements, Tech Lead conditions, and amendments (including import sorting and line-length constraints) have been strictly adhered to.