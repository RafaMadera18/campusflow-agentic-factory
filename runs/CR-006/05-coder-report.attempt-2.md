## CODER REPORT

### Files Changed:
- `campusflow/repository.py`: Added optional `commit: bool = True` parameter to `update_event(...)` to support atomic multi-statement transactions in the service layer.
- `campusflow/service.py`: Updated `modify_event(...)` to validate capacity reductions against active registrations (raising `InvalidEventError` if lowered below active count), and to automatically promote waitlisted users (priority users first, then FIFO arrival order) when capacity is raised, executing both the capacity update and promotions inside a single database transaction (`with self.repository.connection:`) for atomicity.
- `campusflow/api.py`: Configured application startup to read `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` environment variables (comma-separated, stripped, empty by default) and pass them into `CampusFlowService`.
- `tests/product/test_cr006.py`: Added comprehensive acceptance test suite covering AC-CR006.1 through AC-CR006.5, including priority/FIFO promotion on capacity raise, rejection and preservation of state on capacity reduction below active registrations, environment variable configuration of administrators and priority users, atomicity with rollback on mid-promotion failure, and regression protection for CR-001 through CR-005.

### Plan Mapping:
- **TASK-01 / AC-CR006.1, AC-CR006.2, AC-CR006.4**: Implemented in `campusflow/repository.py` and `campusflow/service.py`.
- **TASK-02 / AC-CR006.3**: Implemented in `campusflow/api.py`.
- **TASK-03 / AC-CR006.5**: Implemented in `tests/product/test_cr006.py`.

### Decisions for Humans:
- None. All requirements and tech lead conditions are fully met and verified.