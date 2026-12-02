CODER REPORT:

- **Files changed**:
  - `campusflow/repository.py`: Replaced `find_first_waitlisted` with `list_waitlisted(event_id)` ordered by `id ASC` without altering the database schema.
  - `campusflow/service.py`: Added `priority_users` attribute initialized in `CampusFlowService.__init__`, preserved `register` behavior (ACTIVE below capacity, WAITLISTED when full), and updated `cancel` to promote the highest-priority waitlisted user (priority users in FIFO order first, followed by non-priority users in FIFO order) within a single transaction using repository methods with `commit=False`.
  - `tests/product/test_cr005.py`: Created deterministic product tests covering AC-CR005.1 through AC-CR005.5.

- **How plan maps to changes**:
  - Fully implemented all conditions set by tech lead Rafael Leonardo Madera López (`priority_users: set[str] | None = None` copied in service constructor, no schema/column changes, repository `list_waitlisted` ordered by id, service decider logic for promotion, single transaction in cancellation with `commit=False`, `register` unchanged, no removal or rewriting of existing code/methods/admin/connection logic).

- **Decisions for Human**:
  - None; all requirements and tech lead conditions were fully satisfied and verified.