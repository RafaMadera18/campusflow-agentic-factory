CODER REPORT

### Files Changed:
1. `campusflow/repository.py`:
   - Updated `update_event` to accept an optional `commit: bool = True` parameter supporting transactional atomicity.
2. `campusflow/service.py`:
   - Updated `modify_event` to validate that new capacity is not lower than current active registrations (raising `InvalidEventError` with a clear message and making no changes if violated).
   - Wrapped capacity updates and subsequent waitlist promotions in a database transaction (`with self.repository.connection:`, passing `commit=False`) so capacity changes and waitlisted promotions happen atomically together or not at all.
   - Reused the exact same priority selection logic as `cancel()` (priority users first, then arrival order / FIFO) without duplicating logic.
3. `campusflow/api.py`:
   - Read `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` from environment variables (`os.environ`) upon application startup (comma-separated, stripped of whitespace, empty by default) and passed them into `CampusFlowService`.
4. `tests/product/test_cr006.py`:
   - Added comprehensive product tests covering AC-CR006.1 through AC-CR006.5, including deterministic tests for raising capacity (promoting priority users first then FIFO), rejecting capacity reductions below active registrations, environment variable configuration for admins and priority users, transaction atomicity and rollbacks on promotion failure, and CR-001 through CR-005 regression protection.

### How the Plan maps to changes:
- Task 1 (Capacity modifications & atomic waitlisted promotions / validation): Implemented in `campusflow/repository.py` and `campusflow/service.py`.
- Task 2 (`CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` at startup): Implemented in `campusflow/api.py`.
- Task 3 (Automated test suite): Implemented in `tests/product/test_cr006.py`.

### Things a human must decide:
- Final release and review decisions (standard Factory review/release gating).