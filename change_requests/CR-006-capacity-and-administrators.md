# CR-006 — Capacity changes and configurable administrators

Two gaps found when the finished product was tried end to end:

1. Raising the capacity of an event leaves people on the waitlist while seats are free, and
   lowering it below the number of active registrations silently oversells the event.
2. The administrator of CR-002 and the priority users of CR-005 exist in the code but cannot be
   configured when the application starts, so in the running application nobody is an
   administrator.

## Acceptance Criteria

- AC-CR006.1: when the capacity of an event is raised, waitlisted users are promoted until the
  event is full again, in the same order a cancellation would promote them (priority users first,
  then arrival order).
- AC-CR006.2: the capacity of an event cannot be lowered below its number of active
  registrations; the request is rejected with a clear error and nothing changes.
- AC-CR006.3: the administrators and the priority users are read from the environment when the
  application starts (`CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS`, comma-separated user
  ids, empty by default), so an administrator can modify any event through the API.
- AC-CR006.4: the promotion of AC-CR006.1 and the capacity change happen together or not at all.
- AC-CR006.5: automated tests exist and the behavior of CR-001 to CR-005 does not regress.

## Constraints

Business rules remain in the Service; the API only reads the environment and translates errors.
Do not change who may modify or export an event. No external infrastructure.
