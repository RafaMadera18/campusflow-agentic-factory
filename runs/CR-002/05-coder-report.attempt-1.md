CODER REPORT

### Files Changed
- `campusflow/errors.py`: Added `AuthorizationError` inheriting from `CampusFlowError`.
- `campusflow/repository.py`: Added `update_event` method to persist event modifications (`title`, `capacity`) in SQLite.
- `campusflow/service.py`: Added `admins` injection set (defaulting to empty), implemented `modify_event(event_id, actor_id, title=None, capacity=None)` enforcing that the actor must be the event owner or an admin, checking event existence first (raising `EventNotFoundError` if missing), reusing `create_event` validation rules, and preserving `owner_id`.
- `campusflow/api.py`: Added `PATCH /events/{event_id}` endpoint accepting `X-User-Id` header for the actor and mapping service errors (`EventNotFoundError` -> 404, `AuthorizationError` -> 403, `InvalidEventError`/`CampusFlowError` -> 400).
- `tests/product/test_service.py`: Added robust tests covering AC-CR002.1 through AC-CR002.4 (`test_ac_cr002_1_owner_can_modify_own_event`, `test_ac_cr002_2_administrator_can_modify_any_event`, `test_ac_cr002_3_another_normal_user_receives_clear_authorization_failure`, and `test_ac_cr002_4_authorization_is_enforced_in_service_not_only_api`).

### How the Plan maps to the implementation
- Implemented event modification authorization strictly according to Tech Lead conditions and CR-002 requirements:
  - `modify_event(event_id, actor_id, title=None, capacity=None)` added in `CampusFlowService`.
  - Configurable `admins` set injected in `CampusFlowService.__init__` with empty default.
  - Owner read from stored event (`event.owner_id`), never from client body.
  - `AuthorizationError` with clear message and mapped to 403 HTTP status in API.
  - 404 returned if event does not exist prior to checking authorization.
  - Reuses validation rules and prevents changing `owner_id`.
  - `update_event` added in `repository.py`.
  - `PATCH /events/{event_id}` endpoint with actor in header `X-User-Id`.
  - Comprehensive service and API tests including direct service tests.

### Human Decision / Review Notes
- None; all tech lead conditions and acceptance criteria are fully met and verified.