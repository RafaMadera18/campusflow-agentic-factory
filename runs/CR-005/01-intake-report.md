# Intake Report — CR-005

## Requested Outcome
Implement priority access for joining popular events based on authoritative clarifications provided by the Product Owner.

## Relevant Requirements / Acceptance Criteria
- **Priority Policy**: Priority users are a configurable set of user IDs injected into the Service (empty by default).
- **Popular Event Definition**: An event is considered popular when it is full and has a waitlist.
- **Waitlist Ordering**: Priority does not bypass event capacity; it solely orders the waitlist, placing priority users ahead of non-priority users.
- **Tie-breaking / FIFO**: Among priority users, and among non-priority users, ordering is strictly FIFO by arrival time.
- **Cancellation / Promotion**: When an active registration is cancelled, the first eligible user in that ordered waitlist is promoted.
- **Capacity Threshold**: Below capacity, registrations do not change/reorder.

## Ambiguity and Conflicts
- The initial Change Request was intentionally ambiguous regarding definitions of priority users, popular events, tie-breaking, and waitlist behavior. However, authoritative clarifications from the Product Owner have now fully resolved these ambiguities.

## Likely Repository Areas
- `campusflow/service.py`
- `campusflow/domain.py`
- `tests/product/`

## Recommendation
RECOMMENDATION: PROCEED