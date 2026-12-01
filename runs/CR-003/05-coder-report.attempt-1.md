CODER REPORT

Files changed:
- `campusflow/errors.py`: Added `DuplicateRegistrationError` inheriting from `CampusFlowError`.
- `campusflow/repository.py`: Added `UNIQUE(event_id, user_id)` constraint to the `registrations` table schema.
- `campusflow/service.py`: Added duplicate registration check (`has_registration`) raising `DuplicateRegistrationError` in `register()`.
- `campusflow/api.py`: Updated FastAPI exception handling to map `DuplicateRegistrationError` to HTTP 409 Conflict.
- `tests/product/test_known_gaps.py`: Converted the `xfail` test into an active regression test checking `pytest.raises(DuplicateRegistrationError)` without deleting assertions.
- `tests/product/test_service.py`: Added/renamed tests explicitly named after acceptance criteria `AC-CR003.1`, `AC-CR003.2`, and `AC-CR003.3`.

How the plan maps to them:
- All items from the approved plan and tech lead conditions (`DuplicateRegistrationError`, `UNIQUE(event_id, user_id)` schema constraint without migrating existing databases, active regression test with `pytest.raises`, API 409 response on duplicate, and test naming matching `AC-CR003.n`) have been fully implemented and verified.

Anything a human must decide:
- None. All requirements and conditional instructions from the tech lead have been satisfied and verified.