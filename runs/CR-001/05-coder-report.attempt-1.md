CODER REPORT:

- **Files changed**:
  - `campusflow/domain.py`: Added `status: str = "ACTIVE"` field to `Registration` dataclass.
  - `campusflow/repository.py`: Added `status TEXT NOT NULL DEFAULT 'ACTIVE'` to `registrations` table schema along with conditional `ALTER TABLE` migration support, and updated repository methods (`add_registration`, `count_registrations`, `get_registration`, `find_first_waitlisted`, `update_registration_status`, `list_registrations`) to handle registration statuses and FIFO waitlist ordering.
  - `campusflow/service.py`: Updated `register()` to assign `WAITLISTED` status when capacity is reached (without raising `CapacityReachedError`), and updated `cancel()` to atomically remove registrations, check if the cancelled registration was `ACTIVE`, and promote the first `WAITLISTED` user in FIFO order to `ACTIVE`.
  - `campusflow/api.py`: Removed `CapacityReachedError` from HTTP 409 exception handling (registrations when full now successfully return HTTP 201 with `WAITLISTED` status).
  - `tests/product/test_service.py`: Updated `test_registration_rejects_when_event_is_full` body as specified in tech lead conditions to assert that registering when full produces a `WAITLISTED` registration.
  - `tests/product/test_cr001.py`: Added comprehensive deterministic product tests covering AC-CR001.1 through AC-CR001.5.

- **How the plan maps to changes**:
  - All tasks from the approved plan and tech lead conditions were meticulously implemented, maintaining connection creation/storage unchanged, transactional atomicity on cancellation and promotion, preserving `CapacityReachedError`, ensuring `WAITLISTED` registrations do not promote users upon cancellation, and responding with 201 for both active and waitlisted registrations.

- **Decisions for human review**:
  - None required; all acceptance criteria and tech lead conditions are fully met and verified.