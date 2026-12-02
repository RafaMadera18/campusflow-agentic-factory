CODER REPORT

- **Files Changed**:
  - `campusflow/service.py`: Implemented `export_registrations_csv(event_id, actor_id)` method with event existence check (raising `EventNotFoundError`), authorization check against event owner or `admins` set (raising `AuthorizationError`), filtering for `ACTIVE` status registrations, CSV formatting with columns `event_id`, `user_id`, `status` using `csv` module and `io.StringIO`, and formula injection neutralization (prepending `'` for `user_id` starting with `=`, `+`, `-`, or `@`).
  - `campusflow/api.py`: Added endpoint `GET /events/{event_id}/registrations/export` requiring `X-User-Id` header, returning `Response(content=..., media_type="text/csv")`, and mapping `EventNotFoundError` to 404, `AuthorizationError` to 403, and checking 404 before 403.
  - `tests/product/test_cr004_csv_export.py`: Added automated test suite covering unknown event rejection (`AC-CR004.1`), header + active rows export (`AC-CR004.2`), CSV escaping & formula injection protection (`AC-CR004.3`), and authorization rules (`AC-CR004.4`).

- **Plan Mapping**:
  - Implements all approved plan and tech lead conditions precisely (owner/admin authorization via `X-User-Id`, 404 before 403, `GET /events/{event_id}/registrations/export` with `text/csv`, `csv` module usage, active registrations only, columns `event_id`, `user_id`, `status`, formula injection protection, deterministic tests in `tests/product/test_cr004*.py`, without touching existing endpoints, `self.connection`, or `modify_event`).

- **Human Decision / Review**:
  - Verify that the exported CSV headers and formula neutralization match expected organizer requirements.