# Intake Report: CR-003 — Duplicate Registration Bug

## Requested Outcome
Fix the bug where the baseline allows the same user to register more than once for the same event, ensuring duplicate registrations are rejected clearly while first registrations and different users succeeding are preserved, alongside appropriate regression testing.

## Relevant Requirements / Acceptance Criteria
- **AC-CR003.1**: First registration succeeds.
- **AC-CR003.2**: Duplicate registration is rejected clearly.
- **AC-CR003.3**: Different users can still register.
- **AC-CR003.4**: Regression test demonstrates the defect is fixed.

## Ambiguity / Conflict
None identified. The change request is specific and complete, matching a known deliberate gap in the service layer (`campusflow/service.py`).

## Likely Repository Areas
- `campusflow/service.py`
- `campusflow/errors.py` (if a specific duplicate registration error is needed, or existing error types)
- `tests/product/` (for regression testing)

## Recommendation
RECOMMENDATION: PROCEED