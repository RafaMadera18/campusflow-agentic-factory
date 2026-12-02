CODER REPORT:

- **Files Changed**:
  - `campusflow/repository.py`: Added `list_waitlisted(event_id)` and `commit` parameter support on `add_registration` for transactional waitlist ordering.
  - `campusflow/service.py`: Added `priority_users` parameter (copied and defaulted to empty set), implemented waitlist priority ordering on registration when full, and priority-aware promotion on cancellation in a single transaction.
  - `tests/product/test_cr005.py`: Created product test suite covering AC-CR005.1 through AC-CR005.5, along with regression and negative test cases.

- **How the plan maps to changes**:
  - Implements all criteria specified in CR-005 and tech lead conditions (`priority_users` set, `list_waitlisted` repository method, single transaction commit=False registration/cancellation logic, non-modification of events/admins schema/columns).

- **Human decision items**:
  - None; all requirements and tech lead conditions are fully implemented and verified.