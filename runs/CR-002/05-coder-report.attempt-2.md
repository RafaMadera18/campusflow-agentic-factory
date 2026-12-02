CODER REPORT:

- **Files Changed:**
  - `campusflow/errors.py`: Added `AuthorizationError`.
  - `campusflow/repository.py`: Added `update_event` method to update event title and capacity in SQLite.
  - `campusflow/service.py`: Added `admins` injection support to `CampusFlowService.__init__` and implemented `modify_event(event_id, actor_id, title, capacity)` enforcing authorization rules (owner or admin), event lookup prior to auth checks (returning 404 / `EventNotFoundError` if missing), reusing create validation rules, and protecting `owner_id`.
  - `campusflow/api.py`: Added `EventUpdate` payload model, imported `InvalidEventError`, and implemented `PATCH /events/{event_id}` accepting `X-User-Id` header and mapping service errors (404, 403, 400, etc.).
  - `tests/product/test_service.py`: Added direct unit tests covering AC-CR002.1, AC-CR002.2, AC-CR002.3, and AC-CR002.4.
  - `tests/product/test_cr002_api.py`: Added API integration tests covering successful owner/admin updates, unauthorized access (403), event not found (404), and missing header handling (400).

- **How the plan maps to changes:**
  - Fully satisfies all requirements and acceptance criteria AC-CR002.1 through AC-CR002.4 as well as Rafael Leonardo Madera López's authoritative tech lead conditions.

- **Human Decision Required:**
  - None. All requirements, lint checks, and test cases pass cleanly.