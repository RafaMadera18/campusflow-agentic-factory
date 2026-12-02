CODER REPORT:

- **Files Changed / Created**:
  - `campusflow/errors.py`: Added `AuthorizationError`.
  - `campusflow/repository.py`: Added `update_event` method and connection helper property.
  - `campusflow/service.py`: Added `admins` injection set, implemented `modify_event(event_id, actor_id, title=None, capacity=None)` enforcing owner or admin rule, validating existence first (`EventNotFoundError`), reusing creation validations, and preserving `owner_id`.
  - `campusflow/api.py`: Added `EventUpdate` model and `PATCH /events/{event_id}` endpoint accepting `X-User-Id` header and mapping errors correctly (403 for `AuthorizationError`, 404 for `EventNotFoundError`, 400 for `InvalidEventError`).
  - `tests/product/test_service.py`: Added tests covering AC-CR002.1 through AC-CR002.4 directly on the service.
  - `tests/product/test_cr002_api.py`: Added API integration tests for `PATCH /events/{event_id}`.
  - `tests/product/test_cr002_extra.py`: Added extra robust boundary and edge case tests for partial updates, multi-admin configuration, and empty actor IDs.

- **How the plan maps to the changes**:
  - Fully implements CR-002 requirements and all Tech Lead conditions (service method signature, injectable `admins` set, owner retrieval from stored event, clear `AuthorizationError` / 403, 404 on missing event before auth check, validation reuse, `update_event` in repository, PATCH endpoint with `X-User-Id` header, and thorough test coverage).

- **Decisions for Humans**:
  - None required; all specifications and tech lead conditions have been fully met and verified.