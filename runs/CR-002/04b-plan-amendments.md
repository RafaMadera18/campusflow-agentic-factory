# Amendments of the Tech Lead to the approved plan

Change Request: CR-002

## 1. plan: amendment

- **gate**: plan
- **kind**: amendment
- **instruction**: The API tests fail with 'SQLite objects created in a thread can only be used in that same thread' because TestClient runs endpoints in another thread. Fix it with the smallest change: in campusflow/repository.py pass check_same_thread=False to sqlite3.connect in __init__, and change nothing else about how the connection is created or stored (do NOT turn connection into a property or open a new connection per call; that breaks :memory: databases). Do not delete or rewrite existing code. The new tests must pass with SQLiteCampusFlowRepository() on :memory:. Fix or remove the failing test in tests/product/test_cr002_analyst_strengthening.py only by correcting its expectation to match the behaviour in the Change Request, never by weakening an assertion about authorization.
- **decided_by**: Rafael Leonardo Madera López
- **role**: tech_lead
- **recorded_at**: 2026-12-02T04:09:25.856240+00:00
