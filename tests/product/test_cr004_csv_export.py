import pytest
from fastapi.testclient import TestClient

import campusflow.api as api_module
from campusflow.api import app
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def client():
    service = CampusFlowService(SQLiteCampusFlowRepository(), admins={"admin-boss"})
    api_module.service = service
    return TestClient(app)


def test_ac_cr004_1_unknown_event_rejected(client):
    """AC-CR004.1: Unknown event is rejected (404), checked before 403."""
    response = client.get(
        "/events/99999/registrations/export",
        headers={"X-User-Id": "owner-joe"},
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


def test_ac_cr004_1_event_not_found_before_authorization(client):
    """Verify 404 check happens before 403 for unknown event with unauthorized actor."""
    response = client.get(
        "/events/99999/registrations/export",
        headers={"X-User-Id": "intruder"},
    )
    assert response.status_code == 404


def test_ac_cr004_2_header_plus_active_registrations(client):
    """AC-CR004.2: Header + one row per active registration (excluding waitlisted)."""
    event = api_module.service.create_event("CSV Event", 1, "owner-joe")
    api_module.service.register(event.id, "user-alice")
    api_module.service.register(event.id, "user-bob")  # Waitlisted (capacity 1)

    response = client.get(
        f"/events/{event.id}/registrations/export",
        headers={"X-User-Id": "owner-joe"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")

    lines = response.text.strip().splitlines()
    # Header + 1 active registration (user-bob is waitlisted)
    assert len(lines) == 2
    assert lines[0] == "event_id,user_id,status"
    assert f"{event.id},user-alice,ACTIVE" in lines[1]


def test_ac_cr004_3_csv_escaping_and_formula_neutralization(client):
    """AC-CR004.3: Fields are correctly CSV-escaped and formula injection is neutralized."""
    event = api_module.service.create_event("Escaping Event", 10, "owner-joe")
    api_module.service.register(event.id, "=SUM(A1:A10)")
    api_module.service.register(event.id, "user, with comma")
    api_module.service.register(event.id, 'user "quoted"')
    api_module.service.register(event.id, "@special")
    api_module.service.register(event.id, "+12345")
    api_module.service.register(event.id, "-999")

    response = client.get(
        f"/events/{event.id}/registrations/export",
        headers={"X-User-Id": "owner-joe"},
    )
    assert response.status_code == 200
    text = response.text
    # Formula injection checks: =, @, +, - prefixed with single quote
    assert "'=SUM(A1:A10)" in text
    assert "'@special" in text
    assert "'+12345" in text
    assert "'-999" in text
    assert '"user, with comma"' in text
    assert '"user ""quoted"""' in text


def test_ac_cr004_4_authorization_rules(client):
    """AC-CR004.4 / Tech Lead: Test owner and admin can export, other users get 403."""
    event = api_module.service.create_event("Auth Event", 5, "owner-joe")
    api_module.service.register(event.id, "user-alice")

    # Unauthorized user
    res_unauth = client.get(
        f"/events/{event.id}/registrations/export",
        headers={"X-User-Id": "intruder"},
    )
    assert res_unauth.status_code == 403

    # Admin user
    res_admin = client.get(
        f"/events/{event.id}/registrations/export",
        headers={"X-User-Id": "admin-boss"},
    )
    assert res_admin.status_code == 200

    # Owner user
    res_owner = client.get(
        f"/events/{event.id}/registrations/export",
        headers={"X-User-Id": "owner-joe"},
    )
    assert res_owner.status_code == 200


def test_missing_x_user_id_header(client):
    """Regression / boundary: missing X-User-Id header returns 400."""
    event = api_module.service.create_event("No Header Event", 5, "owner-joe")
    response = client.get(f"/events/{event.id}/registrations/export")
    assert response.status_code == 400
