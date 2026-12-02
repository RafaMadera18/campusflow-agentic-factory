# Intake Report: CR-004 — Registration CSV Export

## 1. Requested Outcome
Enable an organizer to export active event registrations as a CSV format via the application.

## 2. Relevant Requirements & Acceptance Criteria
- **AC-CR004.1**: unknown event is rejected.
- **AC-CR004.2**: header + one row per active registration.
- **AC-CR004.3**: fields are correctly CSV-escaped.
- **AC-CR004.4**: automated tests exist.

## 3. Ambiguities & Conflicts
- No business rule ambiguities or undefined behaviors were found. The acceptance criteria specify event validation (`EventNotFoundError` / 404 rejection), active registrations export structure (header + rows), proper CSV escaping, and automated test coverage.

## 4. Likely Repository Areas
- `campusflow/api.py`: Endpoint definition for exporting event registrations as CSV.
- `campusflow/service.py`: Service logic to retrieve active registrations and format/export CSV data.
- `campusflow/repository.py`: Querying active registrations for an event.
- `tests/`: Automated test suite for the new endpoint and export behaviors.

## 5. Recommendation
RECOMMENDATION: PROCEED