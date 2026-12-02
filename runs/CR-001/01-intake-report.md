## Intake Report — CR-001 (Event Waitlist)

### 1. Requested Outcome
When an event reaches capacity, a new registration must enter a waitlist instead of being rejected. When an active participant cancels, the first waiting user is promoted.

### 2. Relevant Requirements & Acceptance Criteria
- **FR-03 / AC-03.3**: Baseline full capacity behavior is superseded by CR-001 introducing a waitlist.
- **AC-CR001.1**: below capacity remains active.
- **AC-CR001.2**: full event -> WAITLISTED.
- **AC-CR001.3**: waitlist is FIFO.
- **AC-CR001.4**: cancellation promotes first waiting user.
- **AC-CR001.5**: baseline event/list behavior does not regress.
- **NFR-01**: Business rules live in Service; dependency direction `API -> Service -> Repository`.
- **NFR-02**: Business-rule changes require automated tests.

### 3. Ambiguity & Conflict Analysis
The change request and requirements explicitly define the behavior:
- Registration when below capacity: active participant.
- Registration when at capacity: placed on a FIFO waitlist (instead of throwing `CapacityReachedError` / being rejected).
- Cancellation of an active participant: removes active registration and promotes the first waiting user in FIFO order to active status.
- Baseline requirements and tests must not regress.

No undefined business rules, missing edge cases, or internal contradictions remain.

### 4. Likely Repository Areas
- `campusflow/domain.py` (dataclasses/models for registration status/waitlist)
- `campusflow/repository.py` (persistence queries/methods for waitlist storage and promotion logic)
- `campusflow/service.py` (business logic for registration, capacity checking, waitlisting, and promotion upon cancellation)
- `campusflow/api.py` (if API representation or status codes need exposure)
- `tests/product/` (deterministic product tests)

### 5. Recommendation
RECOMMENDATION: PROCEED