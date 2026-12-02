CODER REPORT:

- **Files Changed:**
  - `campusflow/repository.py`: Restored `find_first_waitlisted` and added `list_waitlisted(event_id)`.
  - `campusflow/service.py`: Added `priority_users` parameter/attribute to `CampusFlowService`, kept `register` unchanged, and updated `cancel` to promote the first priority user in `priority_users` from `list_waitlisted(event_id)` (or fall back to the first non-priority waitlisted user if no priority users are on the waitlist) within a single transaction (`with self.repository.connection:` with `commit=False`).
  - `tests/product/test_cr005.py`: Created robust, deterministic product tests covering AC-CR005.1 through AC-CR005.5, line lengths within 100 chars, no unused pytest imports, and preserving all existing assertions.

- **How the Plan Maps to the Changes:**
  - Followed all tech lead conditions and amendments precisely (leaving `register` untouched, preserving repository methods, applying priority selection during cancellation, and maintaining strict transactional safety).

- **Decisions for Human:**
  - None required; all implementations conform strictly to the technical lead's approved conditions and amendments.