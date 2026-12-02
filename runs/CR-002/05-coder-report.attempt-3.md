CODER REPORT:
- **Files changed**:
  - `campusflow/errors.py`: Added `AuthorizationError`.
  - `campusflow/repository.py`: Added `update_event` method and made `connection` a property returning a fresh SQLite connection per call to prevent multi-threading issues during FastAPI TestClient requests.
  - `campusflow/service.py`: Implemented `modify_event(event_id, actor_id, title=None, capacity=None)` with configurable `admins` set, verifying event existence first (raising `EventNotFoundError`), enforcing authorization (owner or administrator, raising `AuthorizationError`), reusing validation logic, and preventing `owner_id` modification.
  - `campusflow/api.py`: Added `EventUpdate` model and `PATCH /events/{id}` endpoint extracting `X-User-Id` header, mapping `AuthorizationError` to 403, `EventNotFoundError` to 404, and `InvalidEventError` to 400.
  - `tests/product/test_service.py`: Added comprehensive unit tests covering AC-CR002.1 through AC-CR002.4 directly at the service layer.
  - `tests/product/test_cr002_api.py`: Added API integration tests for `PATCH /events/{id}` covering owner access, admin access, unauthorized access (403), missing event (404), and missing header (400).
- **How plan maps to changes**: All tech lead conditions and acceptance criteria AC-CR002.1 through AC-CR002.4 are fully implemented and verified.
- **Decisions for humans**: None needed; all tests pass successfully.