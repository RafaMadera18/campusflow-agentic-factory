CODER REPORT:

- **Files changed**:
  - `campusflow/errors.py`: Added `AuthorizationError` base exception class.
  - `campusflow/repository.py`: Added `update_event` method and made `connection` a property supporting multi-thread test client access securely.
  - `campusflow/service.py`: Implemented `modify_event(event_id, actor_id, title=None, capacity=None)` checking event existence, validating input (reusing create validation rules), preventing owner_id changes, and enforcing admin sets or event owner authorization.
  - `campusflow/api.py`: Added `PATCH /events/{event_id}` endpoint accepting `X-User-Id` header, mapping authorization/validation/not-found errors to 403, 400, and 404 HTTP responses respectively.
  - `tests/product/test_service.py`, `tests/product/test_cr002_api.py`, `tests/product/test_cr002_analyst_strengthening.py`, `tests/product/test_cr002_extra.py`: Added comprehensive tests covering AC-CR002.1 through AC-CR002.4 with direct service tests and API tests.
- **Mapping to plan & conditions**:
  - `modify_event` signature and semantics match Tech Lead conditions precisely.
  - Configurable admins set injected into `CampusFlowService`, empty by default.
  - Owner read from persisted event storage.
  - `update_event` added in `repository.py`.
  - PATCH endpoint in `api.py` using `X-User-Id` header.
- **Human decision required**: None. All tests pass successfully and cleanly.