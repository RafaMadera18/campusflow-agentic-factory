An implementation plan has been prepared for Change Request CR-006.

# Implementation Plan — CR-006: Capacity changes and configurable administrators

## Scope
CR-006 addresses two major integration gaps:
1. **Event capacity modifications**:
   - Raising an event's capacity must automatically promote waitlisted users until the event is full again, respecting priority user order first, then arrival order (FIFO), atomically with the capacity change.
   - Lowering capacity below the number of active registrations must be rejected with a clear error and make no changes.
2. **Configuration of administrators and priority users**:
   - Read `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` from environment variables upon application startup (comma-separated user IDs, empty by default).

---

## Requirements & Acceptance Criteria
- **AC-CR006.1**: When the capacity of an event is raised, waitlisted users are promoted until the event is full again, in the same order a cancellation would promote them (priority users first, then arrival order).
- **AC-CR006.2**: The capacity of an event cannot be lowered below its number of active registrations; the request is rejected with a clear error and nothing changes.
- **AC-CR006.3**: Administrators and priority users are read from the environment when the application starts (`CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS`, comma-separated user IDs, empty by default), so an administrator can modify any event through the API.
- **AC-CR006.4**: The promotion of AC-CR006.1 and the capacity change happen together or not at all (atomicity).
- **AC-CR006.5**: Automated tests exist and the behavior of CR-001 to CR-005 does not regress.

---

## Proposed Changes

### 1. `campusflow/errors.py` (or extending existing error classes)
- Ensure an appropriate exception exists for rejecting capacity reductions below active registrations (e.g. `InvalidEventError` or a dedicated subclass `CapacityConflictError` / `InvalidCapacityError` mapped to HTTP 400).

### 2. `campusflow/service.py`
- In `modify_event(...)`:
  - When `capacity` is provided and greater than `event.capacity` (raising capacity):
    - Update event capacity in a transaction.
    - Check active registrations count vs new capacity. While active registrations < new capacity and there are waitlisted users:
      - Select the next waitlisted user to promote (priority users first, then arrival order/FIFO, reusing the exact promotion selection logic from `cancel()`).
      - Promote that user's status to `"ACTIVE"`.
      - Ensure this entire sequence (capacity update + iterations of promotions) is wrapped in a database transaction (`with self.repository.connection:`) to satisfy AC-CR006.4 (atomicity: happens together or not at all).
  - When `capacity` is provided and less than `event.capacity` (lowering capacity):
    - Count current active registrations for the event.
    - If `new_capacity < active_count`, raise `InvalidEventError` (or `InvalidCapacityError`) with a clear error message and make no changes.

### 3. `campusflow/api.py`
- On application startup (module load time where `repo` and `service` are initialized):
  - Read `os.environ.get("CAMPUSFLOW_ADMINS", "")`. Split by comma, strip whitespace, filter out empty strings, and pass as `admins` set to `CampusFlowService`.
  - Read `os.environ.get("CAMPUSFLOW_PRIORITY_USERS", "")`. Split by comma, strip whitespace, filter out empty strings, and pass as `priority_users` set to `CampusFlowService`.

### 4. Tests (`tests/product/`)
- Create `tests/product/test_cr006.py` covering:
  - Raising capacity promotes waitlisted users (non-priority then priority/arrival order) until full.
  - Lowering capacity below active registrations is rejected with a clear error and nothing changes.
  - Environment variables `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` are correctly parsed and applied at startup.
  - Atomicity of capacity increase and promotion.
  - Regression tests ensuring CR-001 through CR-005 remain fully functional.

---

## Architecture & Constraints
- Business logic remains entirely in `CampusFlowService`.
- API only reads environment variables at initialization and translates service exceptions to HTTP status codes.
- Do not change who may modify or export an event.
- No external infrastructure.

---

## Verification Plan
- Run automated test suite with pytest: `pytest`
- Run static analysis / linting: `ruff check .`
- Run security scanners / security checks as part of factory validation.

---

## Task Mapping

TASK | TASK-01 | AC-CR006.1, AC-CR006.2, AC-CR006.4 | campusflow/service.py, campusflow/errors.py | Implement capacity modification logic with atomic waitlisted promotions and capacity-lowering validation
TASK | TASK-02 | AC-CR006.3 | campusflow/api.py | Read CAMPUSFLOW_ADMINS and CAMPUSFLOW_PRIORITY_USERS from environment variables at application startup
TASK | TASK-03 | AC-CR006.5 | tests/product/test_cr006.py | Add comprehensive product test suite for CR-006 and verify no regression across CR-001 to CR-005