CODER REPORT:

- **Files Changed:**
  - `campusflow/repository.py`: Added helper `list_waitlisted(event_id)` ordered by `id ASC` while keeping existing `find_first_waitlisted`.
  - `campusflow/service.py`: Added `priority_users` parameter to constructor, and implemented priority-aware promotion selection on cancellation (`cancel`) using `list_waitlisted`.
  - `tests/product/test_cr005.py`: New product tests covering AC-CR005.1 through AC-CR005.5 with expectations aligned to tech lead guidance (capacity 1 making the first registration active and waitlist starting from the second).
  - `tests/product/test_cr005_strengthened.py`: Strengthened product tests for promotion FIFO ordering among priority and mixed groups.

- **How Plan Maps to Changes:**
  - Configured `priority_users: set[str] | None = None` in `CampusFlowService`.
  - Implemented priority-aware promotion in cancellation within a single transaction (`commit=False`) without modifying `register` or database schema.
  - Ensured strict FIFO tie-breaking within groups.

- **Decisions for Human:**
  - None; all tech lead instructions and amendments have been strictly followed and verified.