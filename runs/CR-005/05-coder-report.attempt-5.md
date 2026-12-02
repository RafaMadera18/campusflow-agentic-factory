CODER REPORT:

- **Files Changed**:
  - `campusflow/repository.py`: Added `list_waitlisted(event_id)` without removing or changing existing methods (retained `find_first_waitlisted`).
  - `campusflow/service.py`: Added `priority_users` parameter and attribute initialization to `CampusFlowService`, and implemented priority-aware promotion on cancellation in a single transaction with `commit=False` while leaving `register` behavior untouched.
  - `tests/product/test_cr005.py`: Created product test suite covering AC-CR005.1 through AC-CR005.5, including priority configuration, waitlist ordering inspectability, capacity preservation, promotion via cancellation (priority FIFO then regular FIFO), below capacity behavior, and edge cases.
- **How Plan Maps to Changes**:
  - Fully implements the approved plan and the tech lead's authoritative conditions & amendments.
  - `register` remains untouched (ACTIVE under capacity, WAITLISTED if full).
  - Priority is applied during `cancel` when selecting which waitlisted user to promote (`priority_users` first in FIFO order by id, falling back to the first non-priority waitlisted user in FIFO order by id).
- **Human Decision / Review**:
  - All automated tests (`pytest`) and style checks (`ruff check`) pass successfully. No existing code, repository methods, or assertions were weakened or removed.