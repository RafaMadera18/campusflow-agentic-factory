CODER REPORT

### Files Changed:
- `campusflow/api.py`: Updated exception handling for registration to remove `CapacityReachedError` mapping (since registrations when full now succeed with `WAITLISTED`).
- `campusflow/domain.py`: Added `status: str = "ACTIVE"` field to the `Registration` domain model.
- `campusflow/repository.py`: Added `status` column support to `registrations` table schema with conditional `ALTER TABLE` migration, updated `add_registration`, `count_registrations`, and `list_registrations`, and added repository methods (`get_registration`, `find_first_waitlisted`, `update_registration_status`).
- `campusflow/service.py`: Updated `register()` to set status to `WAITLISTED` when capacity is reached instead of raising `CapacityReachedError`, and updated `cancel()` to atomically remove registrations and promote the first `WAITLISTED` user if an `ACTIVE` participant cancels.
- `tests/product/test_service.py`: Updated `test_registration_rejects_when_event_is_full` to check `WAITLISTED` status.
- `tests/product/test_cr001.py`: Added product tests covering AC-CR001.1 through AC-CR001.5.
- `tests/product/test_cr001_analyst_strengthening.py`: Added comprehensive analyst tests for negative cases, boundary cases, and regression protection with sorted import blocks conforming to ruff.
- `tests/product/test_cr001_strengthened.py`: Added additional strengthened coverage for CR-001 acceptance criteria.

### How Plan Maps to Changes:
All tasks specified in the approved implementation plan, tech lead conditions, and tech lead amendments have been fully addressed and verified.

### Decisions for Human:
None. All verification gates and linter rules (including ruff import sorting) are satisfied.