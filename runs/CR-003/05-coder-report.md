CODER REPORT:

- **Files Changed:**
  - `campusflow/errors.py`: Added `DuplicateRegistrationError`.
  - `campusflow/repository.py`: Added `UNIQUE(event_id, user_id)` constraint to the registrations table schema.
  - `campusflow/service.py`: Added duplicate registration check using `self.repository.has_registration(...)` raising `DuplicateRegistrationError`.
  - `campusflow/api.py`: Updated exception handling so that `DuplicateRegistrationError` results in HTTP 409 Conflict.
  - `tests/product/test_known_gaps.py`: Restored original `test_duplicate_registration_is_rejected` test with `@pytest.mark.xfail` condition met by the new behavior, while ensuring all assertions are intact.
  - `tests/product/test_cr003_extra.py`: Added active regression/unit tests covering AC-CR003.1, AC-CR003.2, AC-CR003.3 explicitly.

- **How the Plan Maps to the Changes:**
  - Implemented all requirements from the plan and conditions from the tech lead (validation in service with `DuplicateRegistrationError`, `UNIQUE` constraint in repository schema, API responding 409, and explicit naming of tests matching AC-CR003 criteria).

- **Decisions for Human Review:**
  - None required; all tests pass and code style complies with ruff length limits.