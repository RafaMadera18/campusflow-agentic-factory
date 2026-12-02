## CODER REPORT

### Files Changed:
- `campusflow/api.py`: Removed catching of `CapacityReachedError` during event registration (since full events now return `WAITLISTED` rather than raising capacity exceptions).
- `campusflow/domain.py`: Added `status: str = "ACTIVE"` field to `Registration` domain model.
- `campusflow/repository.py`: Added `status` column (`TEXT NOT NULL DEFAULT 'ACTIVE'`) to `registrations` table schema along with conditional `ALTER TABLE` migration. Updated repository methods (`add_registration`, `count_registrations`, `list_registrations`, added `get_registration`, `find_first_waitlisted`, `update_registration_status`) to support status filtering and querying.
- `campusflow/service.py`: Updated `register()` to assign `"WAITLISTED"` status when active registrations reach event capacity, and updated `cancel()` to execute atomically within a transaction and promote the earliest `WAITLISTED` user if an `ACTIVE` participant cancels. Preserved `CapacityReachedError`.
- `tests/product/test_service.py`: Updated `test_registration_rejects_when_event_is_full` per tech lead condition to verify that second registrations result in `WAITLISTED` status.
- `tests/product/test_cr001.py` & `tests/product/test_cr001_strengthened.py`: Added comprehensive product tests covering all acceptance criteria AC-CR001.1 through AC-CR001.5 with lint-clean formatting and documentation citing criteria.

### Plan Mapping & Conditions:
All tech lead conditions met:
- `test_registration_rejects_when_event_is_full` body updated to check `WAITLISTED` status.
- Did not delete or rewrite existing code/connections.
- Added `status TEXT NOT NULL DEFAULT 'ACTIVE'` to registrations and conditional `ALTER TABLE` migration.
- Cancellation and promotion is atomic (`with self.repository.connection:` transaction).
- Preserved `CapacityReachedError` in errors.
- Cancelling `WAITLISTED` does not promote anyone.
- API responds 201 for ACTIVE and WAITLISTED registrations.
- Deterministic tests added without weakening existing assertions.

### Human Decision:
None required; verification passed cleanly.