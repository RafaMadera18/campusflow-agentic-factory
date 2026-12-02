# Implementation Plan — CR-002: Event Modification Authorization

## Scope
Implement event modification authorization rules in the CampusFlow service layer and expose/enforce them correctly.
- Add an `AuthorizationError` (or appropriate authorization error class) in `campusflow/errors.py`.
- Update/implement event modification methods (e.g. `modify_event` or update event capabilities/methods) in `CampusFlowService` within `campusflow/service.py` to check whether the requesting user is either the owner of the event (`event.owner_id`) or an administrator.
- Update/add FastAPI endpoints in `campusflow/api.py` to support modifying events, accepting actor context (e.g., headers, query params, request body, or token/user context depending on existing conventions or adding clear parameters/headers) and mapping authorization errors to clear HTTP error responses (e.g., 403 Forbidden).
- Add robust tests in `tests/product/test_service.py` (and/or API tests) covering AC-CR002.1 through AC-CR002.4.

## Requirements & Acceptance Criteria Traceability
- **AC-CR002.1**: Owner can modify own event. -> Covered by task(s): `TASK-01`, `TASK-02`
- **AC-CR002.2**: Administrator can modify any event. -> Covered by task(s): `TASK-01`, `TASK-02`
- **AC-CR002.3**: Another normal user receives clear authorization failure. -> Covered by task(s): `TASK-01`, `TASK-02`
- **AC-CR002.4**: Authorization is enforced in Service, not only API. -> Covered by task(s): `TASK-01`

## Likely Files to Modify / Create
- `campusflow/errors.py`
- `campusflow/service.py`
- `campusflow/api.py`
- `tests/product/test_service.py` (and possibly new test files or sections)

## Architecture & Security Constraints
- **NFR-01**: Business rules and authorization enforcement must live in the Service layer (`CampusFlowService`).
- **NFR-02**: Automated product tests must verify authorization requirements.
- **NFR-03**: Secure code practices.

## Verification Commands
- `pytest tests/product/test_service.py`
- `pytest`

## Assumptions & Open Questions
- What defines an administrator? We will accept a designated administrator identifier / role check (e.g., user ID being in an admin list or checking `user_id == "admin"` or similar clear administrator mechanism / parameter in service methods). Let's review if there are existing admin conventions or if we should support passing `user_id` / `is_admin` or checking a designated admin user ID/role. Let's check repository files for any existing user/admin definitions. Let's do a quick scan or check. None found in existing service files, so we can define admin check cleanly (e.g. `user_id in admins` or `is_admin` parameter or checking admin role).

Let's list the tasks:
TASK | TASK-01 | AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4 | campusflow/errors.py, campusflow/service.py, tests/product/test_service.py | Implement authorization check and service method for modifying events enforcing owner or admin rule
TASK | TASK-02 | AC-CR002.1, AC-CR002.2, AC-CR002.3 | campusflow/api.py, tests/product/test_service.py | Expose event modification API endpoint mapping authorization failure to HTTP response