CODER REPORT:

- **Files changed**:
  - `campusflow/errors.py`: Added `AuthorizationError` inheriting from `CampusFlowError`.
  - `campusflow/repository.py`: Added `update_event` method and enabled `check_same_thread=False` in `sqlite3.connect` inside `__init__`.
  - `campusflow/service.py`: Added `admins` injection set (defaulting to empty set), implemented `modify_event(event_id, actor_id, title=None, capacity=None)` enforcing owner/admin authorization rules, existence checks (`EventNotFoundError`), and schema/reused validations.
  - `campusflow/api.py`: Added `PATCH /events/{event_id}` endpoint accepting `X-User-Id` header and mapping errors (`EventNotFoundError` -> 404, `AuthorizationError` -> 403, `InvalidEventError` -> 400).
  - `tests/product/test_service.py`, `tests/product/test_cr002_analyst_strengthening.py`, `tests/product/test_cr002_api.py`, `tests/product/test_cr002_extra.py`: Added comprehensive unit and API tests covering AC-CR002.1 through AC-CR002.4 (owner modification, admin modification, normal user authorization failure, and service-layer enforcement including existence checks before auth and validation reuse).

- **How the plan maps to changes**:
  - Fully implements CR-002 requirements, Tech Lead conditions, and Tech Lead amendments (including `check_same_thread=False` on `sqlite3.connect`).

- **Decisions for human review**:
  - All unit and API tests pass successfully across `:memory:` SQLite repositories.