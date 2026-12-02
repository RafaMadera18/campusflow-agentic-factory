# Implementation Plan — CR-001 (Event Waitlist)

## Scope
Implement the event waitlist feature according to change request CR-001 and acceptance criteria:
- **AC-CR001.1**: below capacity remains active.
- **AC-CR001.2**: full event -> `WAITLISTED` (instead of being rejected with `CapacityReachedError`, registration is accepted with status `WAITLISTED`).
- **AC-CR001.3**: waitlist is FIFO (ordered by registration time/ID sequence).
- **AC-CR001.4**: cancellation promotes first waiting user (when an active participant cancels, the earliest `WAITLISTED` user for that event is promoted to active status).
- **AC-CR001.5**: baseline event/list behavior does not regress.

## Proposed Changes

### 1. Domain Model (`campusflow/domain.py`)
- Update `Registration` or introduce status handling (e.g. `status: str` or `status: RegistrationStatus` with values `"ACTIVE"` and `"WAITLISTED"`, or similar clear representation) to distinguish active registrations from waitlisted registrations.
- Ensure backwards compatibility with existing code/tests where appropriate (or update registrations structure/dataclass fields cleanly).

### 2. Repository (`campusflow/repository.py`)
- Update schema for `registrations` table to track status (e.g., `status TEXT NOT NULL DEFAULT 'ACTIVE'`) and timestamp or auto-incrementing ID for FIFO ordering.
- Add queries/methods in `SQLiteCampusFlowRepository` to:
  - Add a registration with a specific status (`ACTIVE` or `WAITLISTED`).
  - Count active registrations (capacity check).
  - Find the first waitlisted registration for an event (`ORDER BY id ASC LIMIT 1`).
  - Update registration status (e.g., promote `WAITLISTED` to `ACTIVE`).
  - List registrations (optionally filtered or ordered correctly).

### 3. Service (`campusflow/service.py`)
- Update `register()` business logic:
  - If active registration count `< event.capacity`, store registration as `ACTIVE`.
  - If active registration count `>= event.capacity`, store registration as `WAITLISTED` (instead of raising `CapacityReachedError`).
- Update `cancel()` business logic:
  - When an active registration is cancelled and removed, query for the first waiting user (`WAITLISTED`) in FIFO order for that event.
  - If a waiting user exists, promote them from `WAITLISTED` to `ACTIVE`.

### 4. API & Errors (`campusflow/api.py`, `campusflow/errors.py`)
- Ensure API response objects reflect registration status (`ACTIVE` vs `WAITLISTED`).
- Review exception handling (e.g., `CapacityReachedError` may no longer be raised on registration, or reserved for other scenarios, while waitlisting succeeds with status `WAITLISTED`).

### 5. Tests (`tests/product/`)
- Add comprehensive product tests covering all AC-CR001 acceptance criteria:
  - Registering below capacity creates an active registration.
  - Registering when full creates a waitlisted registration (`WAITLISTED`).
  - Waitlist ordering is FIFO (multiple waitlisted users are promoted in order).
  - Cancelling an active participant promotes the first waiting user.
  - Baseline behavior does not regress.

## Architecture Constraints
- **NFR-01**: Business rules live in Service; dependency direction `API -> Service -> Repository`.
- **NFR-02**: Business-rule changes require automated tests.
- **Constraints**: No external infrastructure.

## Verification Commands
```bash
pytest
```

## Tasks

TASK | TASK-01 | AC-CR001.1, AC-CR001.2, AC-CR001.3, AC-CR001.4, AC-CR001.5 | campusflow/domain.py, campusflow/repository.py, campusflow/service.py, campusflow/api.py | Update domain, repository schema and methods, service registration and cancellation promotion logic, and API models for waitlist support.
TASK | TASK-02 | AC-CR001.1, AC-CR001.2, AC-CR001.3, AC-CR001.4, AC-CR001.5 | tests/product/test_service.py, tests/product/test_cr001.py | Add deterministic product tests covering below capacity, full event waitlisting, FIFO waitlist order, cancellation promotion, and regression protection.