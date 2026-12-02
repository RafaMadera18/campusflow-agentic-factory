import pytest
from fastapi.testclient import TestClient

import campusflow.api as api_module
from campusflow.api import app
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def client():
    # Configure service with an admin for API testing
    service = CampusFlowService(SQLiteCampusFlowRepository(), admins={"admin-boss"})
    api_module.service = service
    return TestClient(app)


def test_api_patch_event_owner(client):
    # Create event directly via service or API
    event = api_module.service.create_event("API Event", 5, "owner-joe")
    response = client.patch(
        f"/events/{event.id}",
        json={"title": "Updated via API"},
        headers={"X-User-Id": "owner-joe"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Updated via API"
    assert data["owner_id"] == "owner-joe"


def test_api_patch_event_admin(client):
    event = api_module.service.create_event("API Event 2", 5, "owner-joe")
    response = client.patch(
        f"/events/{event.id}",
        json={"capacity": 50},
        headers={"X-User-Id": "admin-boss"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["capacity"] == 50


def test_api_patch_event_unauthorized(client):
    event = api_module.service.create_event("API Event 3", 5, "owner-joe")
    response = client.patch(
        f"/events/{event.id}",
        json={"title": "Hacked"},
        headers={"X-User-Id": "intruder-user"},
    )
    assert response.status_code == 403
    assert "not authorized" in response.json()["detail"]


def test_api_patch_event_not_found(client):
    response = client.patch(
        "/events/99999",
        json={"title": "Ghost"},
        headers={"X-User-Id": "admin-boss"},
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


def test_api_patch_missing_x_user_id_header(client):
    event = api_module.service.create_event("API Event 4", 5, "owner-joe")
    response = client.patch(
        f"/events/{event.id}",
        json={"title": "No Header"},
    )
    # FastAPI missing header returns 400 Bad Request as implemented in modify_event endpoint
    assert response.status_code == 400
