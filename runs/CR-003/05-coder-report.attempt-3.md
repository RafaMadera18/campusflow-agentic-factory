CODER REPORT

- **Files Changed:**
  - `campusflow/errors.py`: Added `DuplicateRegistrationError` exception inheriting from `CampusFlowError`.
  - `campusflow/repository.py`: Added `UNIQUE(event_id, user_id)` constraint to the `registrations` table schema.
  - `campusflow/service.py`: Updated `register()` to check `has_registration()` and raise `DuplicateRegistrationError` when attempting to register an already registered user.
  - `campusflow/api.py`: Updated the FastAPI endpoint `/events/{event_id}/registrations` to map `DuplicateRegistrationError` to HTTP 409 Conflict.
  - `tests/product/test_known_gaps.py`: Converted the old xfail test into an active test named `test_ac_cr003_4_duplicate_registration_is_rejected` verifying first registration success, duplicate rejection with `DuplicateRegistrationError`, different user registrations succeeding, and correct total counts.

- **How the Plan Maps:**
  - Fully implemented the tech lead conditions and plan: service validation with `DuplicateRegistrationError`, `UNIQUE` constraint in schema without migrating existing DBs, conversion of `xfail` to active test using `pytest.raises`, HTTP 409 response on duplicate, and test naming aligned with `AC-CR003.n`.

- **Decisions for Human:**
  - None required; all unit tests pass successfully.