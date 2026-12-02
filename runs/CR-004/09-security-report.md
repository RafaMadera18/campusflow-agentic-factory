# Security Review Report — CR-004

## Overview
This security review evaluates the changes introduced in Change Request **CR-004 (Registration CSV Export)**.
The changes implement a new endpoint (`GET /events/{event_id}/registrations/export`), supporting service logic in `CampusFlowService`, and corresponding tests in `tests/product/test_cr004_csv_export.py`.

## Review Findings

1. **Input Validation and Error Ordering**:
   - The export endpoint validates event existence prior to checking authorization:
     ```python
     event = self.repository.get_event(event_id)
     if event is None:
         raise EventNotFoundError(f"event {event_id} not found")
     if actor_id != event.owner_id and actor_id not in self.admins:
         raise AuthorizationError(...)
     ```
   - This correctly returns HTTP 404 for unknown events regardless of user authorization status, mitigating information disclosure (preventing unauthorized users from probing whether arbitrary event IDs exist by observing 403 vs 404 responses).

2. **Authorization Control**:
   - Access to registration data export is properly restricted to the event owner (`event.owner_id`) or system administrators (`self.admins`), matching security patterns established in previous change requests (e.g., CR-002).

3. **CSV Injection Prevention**:
   - The service logic checks fields for potential spreadsheet/CSV formula injection characters (`=`, `+`, `-`, `@`) and neutralizes them with a single quote prefix (`'`), in addition to utilizing Python's robust `csv.writer` module for standard field delimiter escaping and quoting.

4. **Secrets and Data Exposure**:
   - Exported records contain strictly non-sensitive registration metadata (`event_id`, `user_id`, `status`). No secrets, credentials, or unrelated user data are exposed.

5. **Automated Scanning**:
   - **Semgrep**: 0 findings.
   - **pip-audit**: 0 vulnerable dependencies.
   - **Secret Scan**: PASS.

---

FINDINGS: NONE