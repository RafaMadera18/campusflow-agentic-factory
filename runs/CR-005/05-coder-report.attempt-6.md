CODER REPORT:

- `campusflow/repository.py`: Added `list_waitlisted` method to fetch waitlisted users in order of arrival (by ID).
- `campusflow/service.py`: Updated `__init__` to accept `priority_users` and updated `cancel` logic to prioritize waitlisted users based on `priority_users` membership, while maintaining FIFO for both groups.
- `tests/product/test_cr005.py`: Added comprehensive product tests covering all AC-CR005 requirements.
- `tests/product/test_cr005_strengthened.py`: Added additional test coverage for promotion scenarios.

The logic in `cancel` now correctly adheres to the requirement: the first waitlisted user who is in `priority_users` (by arrival time) is promoted; if no priority user is in the waitlist, the first waitlisted user (by arrival time) is promoted. This is executed within a single transaction without altering `register`.