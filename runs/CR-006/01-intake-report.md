# Intake Report — CR-006

## Change Request Overview
CR-006 addresses two integration gaps discovered during end-to-end testing:
1. Event capacity modifications:
   - Raising capacity must automatically promote waitlisted users until the event is full again (respecting priority user order first, then arrival order), atomically with the capacity change.
   - Lowering capacity below active registrations must be rejected with a clear error and make no changes.
2. Configuration of administrators and priority users:
   - Administrators (`CAMPUSFLOW_ADMINS`) and priority users (`CAMPUSFLOW_PRIORITY_USERS`) must be read from environment variables (`comma-separated user ids, empty by default`) upon application startup.

## Relevant Acceptance Criteria
- **AC-CR006.1**: When event capacity is raised, waitlisted users are promoted until the event is full again (priority users first, then arrival order).
- **AC-CR006.2**: Capacity cannot be lowered below active registrations; request is rejected with a clear error and nothing changes.
- **AC-CR006.3**: Administrators and priority users are read from environment variables (`CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS`, comma-separated user ids, empty by default) at startup.
- **AC-CR006.4**: Promotion and capacity change happen together or not at all (atomicity).
- **AC-CR006.5**: Automated tests exist and behavior of CR-001 to CR-005 does not regress.

## Constraints & Business Rules
- Business rules remain in the Service; the API only reads the environment and translates errors.
- Do not change who may modify or export an event.
- No external infrastructure.

## Ambiguities & Conflicts
None identified. All requirements, environment variable names, default behaviors, error handling expectations, and promotion order rules are explicitly specified in the acceptance criteria and constraints.

## Likely Repository Areas
- `campusflow/service.py` (Service business logic for capacity modification, promotion logic, and initialization/integration with priority users and admins)
- `campusflow/api.py` (Reading environment variables `CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS` at startup/app initialization and translating errors)
- `campusflow/errors.py` (Any necessary error definitions or handling for lowering capacity below active registrations)
- Test files (`tests/product/...`) for verification and regression prevention.

RECOMMENDATION: PROCEED