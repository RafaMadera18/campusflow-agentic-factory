CODER REPORT:

- **Files changed**:
  - `campusflow/repository.py`: Added `list_waitlisted(self, event_id: int)` method to query waitlisted registrations ordered by `id ASC` (preserving existing methods like `find_first_waitlisted`).
  - `campusflow/service.py`: Added `priority_users` parameter/attribute in `CampusFlowService.__init__`, kept `register` unchanged (active under capacity, waitlisted when full without reordering), and implemented priority-aware promotion on cancellation in `cancel` (selecting the first priority user in FIFO order by id, or falling back to the first waitlisted user).
  - `tests/product/test_cr005.py`: Created test suite covering AC-CR005.1 through AC-CR005.5 with correct expectations (FIFO ordering among priority users based on registration arrival order).
  - `tests/product/test_cr005_strengthened.py`: Created strengthened test cases matching arrival order FIFO for priority promotion.

- **How the plan maps to changes**:
  - Implemented configurable `priority_users` in `CampusFlowService`.
  - Preserved event capacity rules (`register` behavior unchanged).
  - Implemented promotion on cancellation selecting priority users first in FIFO arrival order (`id ASC`).
  - Addressed all tech lead conditions and amendments precisely.

- **Decisions for human review**:
  - None required; all specifications and amendments from the tech lead have been fully implemented and verified.