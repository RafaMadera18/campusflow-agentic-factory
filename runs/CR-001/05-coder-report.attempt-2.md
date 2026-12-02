CODER REPORT:

- **Files changed**:
  - `campusflow/domain.py`: Added `status: str = "ACTIVE"` field to `Registration`.
  - `campusflow/repository.py`: Added `status` column (`TEXT NOT NULL DEFAULT 'ACTIVE'`) with conditional migration logic in schema creation, updated `add_registration`, `count_registrations`, `list_registrations`, and added repository helper methods (`get_registration`, `find_first_waitlisted`, `update_registration_status`) for waitlist querying and status updates.
  - `campusflow/service.py`: Updated `register()` to assign `WAITLISTED` status when capacity is reached instead of raising `CapacityReachedError`. Updated `cancel()` to execute atomically within a transaction block (`with self.repository.connection:`) and promote the first `WAITLISTED` user to `ACTIVE` in FIFO order (`ORDER BY id ASC LIMIT 1`) if an active participant cancels.
  - `campusflow/api.py`: Removed unused `CapacityReachedError` import.
  - `tests/product/test_service.py`: Updated existing `test_registration_rejects_when_event_is_full` to assert status `WAITLISTED` per tech lead instructions, and removed unused imports.
  - `tests/product/test_cr001.py`: Added new product tests covering acceptance criteria AC-CR001.1 through AC-CR001.5.
  - `tests/product/test_cr001_strengthened.py`: Added strengthened product tests covering acceptance criteria and preservation of `CapacityReachedError`.

- **How plan maps to changes**:
  - Implemented domain, repository, service, API adjustments, and robust product tests covering all criteria for CR-001 while adhering strictly to all tech lead conditions (atomic cancellation and promotion, conditional table migration, preserving `CapacityReachedError`, maintaining method/test names and code).

- **Decisions for human**:
  - None required; all verification checks pass cleanly.