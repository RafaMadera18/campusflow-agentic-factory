CODER REPORT

### Files Changed:
1. `campusflow/errors.py`:
   - Added `AuthorizationError` inheriting from `CampusFlowError`.
2. `campusflow/repository.py`:
   - Added `update_event(self, event_id: int, title: str, capacity: int) -> Event` to execute SQLite update and return the updated event.
3. `campusflow/service.py`:
   - Updated `CampusFlowService.__init__` to accept an optional `admins: set[str] | None` (empty by default).
   - Implemented `modify_event(self, event_id: int, actor_id: str, title: str | None = None, capacity: int | None = None)` checking existence first (`EventNotFoundError`), verifying actor is either event owner (`event.owner_id`) or in `self.admins` (`AuthorizationError`), reusing creation validation rules, and retaining original `owner_id`.
4. `campusflow/api.py`:
   - Added `EventUpdate` model and `@app.patch("/events/{event_id}")` endpoint accepting `X-User-Id` header and mapping exceptions (`EventNotFoundError` -> 404, `AuthorizationError` -> 403, `InvalidEventError` -> 400).
5. `tests/product/test_service.py` & associated test files (`tests/product/test_cr002_*.py`):
   - Added robust tests covering AC-CR002.1 through AC-CR002.4 (owner modification, admin modification, normal user authorization failure, and service-layer enforcement including existence checks before auth and validation reuse).

### Plan Mapping & Tech Lead Conditions:
- `modify_event(event_id, actor_id, title=None, capacity=None)` in Service: implemented.
- `admins` = configurable injected set in Service, empty by default, no fixed IDs in code: implemented.
- Owner read from saved event, never from client body: implemented (`event.owner_id`).
- `AuthorizationError` with clear message, 403 in API: implemented.
- 404 if event does not exist before authorizing: implemented.
- Reuse `create_event` validations and disallow changing `owner_id`: implemented.
- Add `update_event` in `repository.py`: implemented.
- `PATCH /events/{id}` with actor in `X-User-Id` header: implemented.
- Direct Service tests and API tests covering AC-CR002.1 to .4: implemented.