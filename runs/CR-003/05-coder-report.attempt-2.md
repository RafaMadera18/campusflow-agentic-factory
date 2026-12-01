CODER REPORT:

- **Files changed**:
  - `campusflow/errors.py`: Added `DuplicateRegistrationError`.
  - `campusflow/repository.py`: Added `UNIQUE(event_id, user_id)` constraint to the `registrations` table schema.
  - `campusflow/service.py`: Added duplicate registration validation via `repository.has_registration(...)` raising `DuplicateRegistrationError`.
  - `campusflow/api.py`: Updated exception handling for `DuplicateRegistrationError` to return status code `409 Conflict`.
  - `tests/product/test_known_gaps.py`: Removed `xfail` and converted into an active test using `pytest.raises(DuplicateRegistrationError)` matching AC-CR003.2 and AC-CR003.4.
  - `tests/product/test_service.py`: Added AC-CR003 specific tests (`test_ac_cr003_2_duplicate_registration_rejected`, `test_ac_cr003_3_different_users_can_register`, and named AC-CR003.1 test).
  - `tests/product/test_cr003_regression.py`: Added dedicated AC-CR003.4 regression test verifying duplicate registration rejection preserves exact registration count.

- **How plan maps to changes**:
  - Validated duplicate registration in the service layer with `DuplicateRegistrationError`.
  - Added `UNIQUE(event_id, user_id)` constraint in the database schema without migrating existing databases.
  - Converted the xfail test into an active test with `pytest.raises` and assertions intact.
  - Configured API to respond with 409 status code on duplicate registration.
  - Named all new/updated tests with their respective acceptance criteria (`AC-CR003.1`, `AC-CR003.2`, `AC-CR003.3`, `AC-CR003.4`).

- **Human decisions**:
  - None required; all tech lead conditions and acceptance criteria have been fully met and verified.