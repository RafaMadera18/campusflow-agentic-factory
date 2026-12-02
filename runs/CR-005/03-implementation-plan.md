# Implementation Plan — CR-005: Priority Access

## Scope
Implement priority user access for joining popular events in `CampusFlow`.
Specifically:
1. Support a configurable set of priority user IDs injected into `CampusFlowService` (`priority_users: set[str] | None = None`, empty by default).
2. Define a "popular event" as an event that is full (`count_registrations >= event.capacity`) and has at least one waitlisted user (or waitlist state).
3. Ensure priority never bypasses event capacity: priority users registering when an event is full are placed in the waitlist ahead of existing non-priority waitlisted users.
4. Tie-breaking and FIFO:
   - Among priority users, ordering on the waitlist is strictly FIFO by arrival time.
   - Among non-priority users, ordering on the waitlist is strictly FIFO by arrival time.
   - Priority users are always placed ahead of non-priority users in the waitlist.
5. Cancellation / Promotion: When an active registration is cancelled, the first eligible user in that ordered waitlist (priority waitlisted users first in FIFO order, followed by non-priority waitlisted users in FIFO order) is promoted to `ACTIVE`.
6. Capacity Threshold: Below capacity (`count_registrations < event.capacity`), registrations do not change or reorder (normal active registration).

## Requirements & Acceptance Criteria
- **AC-CR005.1 (Priority Configuration)**: `CampusFlowService` accepts an optional `priority_users` set/iterable (empty by default) in its constructor.
- **AC-CR005.2 (Waitlist Priority Ordering)**: When an event is full (popular event), a priority user registering is placed on the waitlist ahead of any existing non-priority waitlisted users, maintaining FIFO among priority users and FIFO among non-priority users.
- **AC-CR005.3 (Capacity Preservation)**: Priority users cannot register as `ACTIVE` if the event capacity is reached; they are waitlisted (just positioned before non-priority waitlisted users).
- **AC-CR005.4 (Promotion via Cancellation)**: When an active registration is cancelled on a popular event, the highest-priority waitlisted user (priority users in FIFO order, then non-priority users in FIFO order) is promoted to `ACTIVE`.
- **AC-CR005.5 (Below Capacity Normal Behavior)**: Below event capacity, registrations are `ACTIVE` regardless of priority status, and no reordering occurs.

## Likely Files to Change
- `campusflow/service.py` (add `priority_users` attribute, implement priority check on register and waitlist ordering/promotion logic)
- `campusflow/repository.py` (if repository helper queries need ordering by priority or if service handles sorting/querying waitlist appropriately)
- `tests/product/test_cr005.py` (new product test suite for CR-005)

## Architecture & Security Constraints
- Maintain existing database schema and transaction boundaries (`with self.repository.connection:`).
- Keep pure service business logic robust against race conditions and atomic.
- No new external dependencies.

## Verification Commands
- `pytest tests/product/test_service.py tests/product/test_cr005.py`
- `pytest`

## Assumptions & Open Questions
- Authoritative clarifications from the Product Owner have fully resolved ambiguities regarding priority configuration, popular event definition, waitlist ordering, tie-breaking (FIFO), promotion on cancellation, and capacity preservation.

---

TASK | TASK-01 | AC-CR005.1, AC-CR005.2, AC-CR005.3, AC-CR005.4, AC-CR005.5 | campusflow/service.py, campusflow/repository.py, tests/product/test_cr005.py | Implement configurable priority users, waitlist priority ordering, and priority-aware promotion on cancellation.