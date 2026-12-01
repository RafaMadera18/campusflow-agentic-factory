# Implementation Plan — CR-003: Duplicate Registration Bug

## Scope
Fix the duplicate registration defect in `CampusFlowService.register()` and/or repository so that attempting to register the same user multiple times for the same event is rejected clearly (raising a specific or appropriate exception), while ensuring first registrations and registrations by different users succeed, and adding/updating regression tests.

## Requirements & Acceptance Criteria
- **AC-CR003.1**: First registration succeeds.
- **AC-CR003.2**: Duplicate registration is rejected clearly.
- **AC-CR003.3**: Different users can still register.
- **AC-CR003.4**: Regression test demonstrates the defect is fixed.

## Likely Files to Modify / Create
- `campusflow/errors.py` (add `DuplicateRegistrationError` if needed or use an appropriate existing/new error type)
- `campusflow/service.py` (check `repository.has_registration` before registering and raise error)
- `tests/product/test_known_gaps.py` (remove `xfail` and turn into active regression test, or move/add tests in `tests/product/test_service.py`)

## Architecture & Design Constraints
- Maintain separation of concerns between `CampusFlowService` and `SQLiteCampusFlowRepository`.
- Service layer should check if the user is already registered (`self.repository.has_registration(event_id, user_id)`) before calling `add_registration`.
- Define a clear exception class in `campusflow/errors.py` (e.g., `DuplicateRegistrationError` inheriting from `CampusFlowError`) if appropriate, or check if existing errors apply (though a dedicated `DuplicateRegistrationError` provides the clearest rejection).

## Security Considerations
- No authentication/authorization changes needed for CR-003, but ensure correct user identification is maintained.

## Verification Commands
- `pytest`
- `pytest tests/product/test_service.py tests/product/test_known_gaps.py`

## Assumptions & Open Questions
- Assumption: `DuplicateRegistrationError` should be added to `campusflow/errors.py` to ensure duplicate registration is rejected clearly with a distinct exception type.

---

TASK | TASK-01 | AC-CR003.1, AC-CR003.2, AC-CR003.3, AC-CR003.4 | campusflow/errors.py, campusflow/service.py, tests/product/test_known_gaps.py, tests/product/test_service.py | Implement duplicate registration check and exception, and ensure regression tests pass.