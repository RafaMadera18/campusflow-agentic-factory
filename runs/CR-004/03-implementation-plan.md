An implementation plan has been prepared for Change Request CR-004 (Registration CSV Export).

---

# Implementation Plan: CR-004 — Registration CSV Export

## Scope
Enable organizers to export active event registrations as a CSV format via the application.
- Validate event existence (rejecting unknown events with a 404 error).
- Retrieve active registrations for the specified event and format them into CSV containing a header row and one row per active registration.
- Ensure correct CSV escaping of fields (using Python's built-in `csv` module or standard CSV escaping rules).
- Provide comprehensive automated tests covering service and API layers, including edge cases (empty registrations, special characters requiring CSV escaping, unknown event rejection).

---

## Requirements & Acceptance Criteria
- **AC-CR004.1**: Unknown event is rejected (returns HTTP 404 / `EventNotFoundError`).
- **AC-CR004.2**: Header + one row per active registration (e.g. columns like `event_id`, `user_id`, `status` or similar appropriate active registration fields).
- **AC-CR004.3**: Fields are correctly CSV-escaped (handling quotes, commas, newlines correctly).
- **AC-CR004.4**: Automated tests exist.

---

## Architecture & Design Constraints
1. **Service & Repository Layer**:
   - Add a method in `CampusFlowService` (e.g., `export_active_registrations_csv(event_id: int) -> str` or similar) that:
     - Checks if the event exists (`EventNotFoundError` if not).
     - Queries active registrations for the event (`status == "ACTIVE"`).
     - Formats the header and active registration rows into CSV format string (using Python's `csv` module with `StringIO`).
2. **API Layer (`campusflow/api.py`)**:
   - Expose an endpoint, e.g., `GET /events/{event_id}/registrations/export` or `GET /events/{event_id}/export`. Let's use `GET /events/{event_id}/registrations/export` (or `GET /events/{event_id}/export`, or support standard CSV content type `text/csv`). Wait, let's check what naming convention or existing routes exist:
     - Existing endpoints:
       - `GET /events`
       - `POST /events`
       - `PATCH /events/{event_id}`
       - `POST /events/{event_id}/registrations`
       - `DELETE /events/{event_id}/registrations/{user_id}`
     - A clean, intuitive REST endpoint for exporting active registrations for an event: `GET /events/{event_id}/registrations/export` (or `GET /events/{event_id}/export`). Let's provide `GET /events/{event_id}/registrations/export` (and/or `GET /events/{event_id}/export` if needed, but `GET /events/{event_id}/registrations/export` fits well under registrations). Let's support `GET /events/{event_id}/registrations/export` returning `text/csv` media type (using FastAPI `PlainTextResponse` or `Response(content=..., media_type="text/csv")`).
   - Catch `EventNotFoundError` and raise `HTTPException(404, str(exc))`.

---

## Proposed Changes & Files
1. **`campusflow/service.py`**:
   - Add service method `export_registrations_csv(self, event_id: int) -> str`:
     - Validate event exists (`EventNotFoundError`).
     - Retrieve registrations via repository (`list_registrations(event_id)`).
     - Filter for `ACTIVE` status (or repository helper if desired, e.g., filtering `r.status == "ACTIVE"`).
     - Build CSV using `csv.writer` / `io.StringIO` with header `["event_id", "user_id", "status"]` (or fields `event_id`, `user_id`, `status`).
2. **`campusflow/api.py`**:
   - Add endpoint `GET /events/{event_id}/registrations/export`:
     - Calls `service.export_registrations_csv(event_id)`.
     - Returns `Response(content=csv_data, media_type="text/csv")` (or `PlainTextResponse(csv_data, media_type="text/csv")`).
     - Catches `EventNotFoundError` -> 404.
3. **`tests/product/test_cr004_csv_export.py`**:
   - Automated tests (AC-CR004.4) covering:
     - Unknown event rejection (AC-CR004.1 -> 404).
     - Header + active registrations rows (AC-CR004.2).
     - CSV escaping with commas, quotes, special characters in `user_id` (AC-CR004.3).
     - Waitlisted registrations are excluded from active export (active only).

---

## Security Considerations
- Ensure user data exported does not contain secrets or sensitive tokens. (Registrations only contain `event_id`, `user_id`, `status`).
- Ensure CSV injection / formula injection defense if user IDs could start with `=`, `+`, `-`, `@`, or follow standard CSV safety practices (though standard `csv` module quoting protects against field delimiter breakout, standard CSV escaping handles quotes and commas correctly).
- Verify authentication/authorization if required by change request (CR-004 specifies: "An organizer can export active event registrations as CSV." - note that CR-002 handled event modification authorization via `X-User-Id`. For CR-004, does it require an organizer auth header or is it open/public? Let's check change request CR-004 text: "An organizer can export active event registrations as CSV. - AC-CR004.1: unknown event is rejected. - AC-CR004.2: header + one row per active registration. - AC-CR004.3: fields are correctly CSV-escaped. - AC-CR004.4: automated tests exist."). It does not mandate strict owner/admin auth check in ACs, but keeping it accessible or mirroring event read/registration patterns is standard. Let's make sure it handles unknown event rejection with 404.

---

## Verification Commands
- `pytest`
- `python -m pytest tests/product/test_cr004_csv_export.py`

---

## Task Breakdown

TASK | TASK-01 | AC-CR004.1, AC-CR004.2, AC-CR004.3 | campusflow/service.py, campusflow/api.py, tests/product/test_cr004_csv_export.py | Implement CSV export service method, API endpoint with 404 handling for unknown events, header + active rows formatting, CSV escaping, and automated test suite.