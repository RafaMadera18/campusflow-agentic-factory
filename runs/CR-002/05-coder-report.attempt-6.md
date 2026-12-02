CODER REPORT:

- **Files Changed / Created:**
  - `campusflow/errors.py`: Added `AuthorizationError`.
  - `campusflow/repository.py`: Added `update_event` method to update event details in SQLite and corrected connection property handling.
  - `campusflow/service.py`: Implemented `modify_event(event_id, actor_id, title=None, capacity=None)` with configurable `admins` set (defaulting to empty), owner lookup from stored event (never client body), reuse of `create_event` validations, and `AuthorizationError` enforcement.
  - `campusflow/api.py`: Added `PATCH /events/{event_id}` endpoint accepting `X-User-Id` header and mapping errors to HTTP status codes (403 for `AuthorizationError`, 404 for `EventNotFoundError`, etc.).
  - `tests/product/test_service.py`, `tests/product/test_cr002_api.py`, `tests/product/test_cr002_extra.py`: Added comprehensive unit and API tests covering acceptance criteria AC-CR002.1 through AC-CR002.4.

- **How the plan maps to the changes:**
  - Fully implemented all requirements and tech lead conditions for CR-002 (Event Modification Authorization).

- **Decisions / Human Review:**
  - None required; all specifications and tech lead conditions have been adhered to and verified.