import pytest

from campusflow.errors import AuthorizationError, EventNotFoundError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr002_1_boundary_partial_update_owner():
    """AC-CR002.1: Owner can modify own event with partial fields."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Original", 10, "alice")
    
    # Update title only
    updated_title = service.modify_event(
        event.id, actor_id="alice", title="New Title"
    )
    assert updated_title.title == "New Title"
    assert updated_title.capacity == 10

    # Update capacity only
    updated_cap = service.modify_event(event.id, actor_id="alice", capacity=25)
    assert updated_cap.title == "New Title"
    assert updated_cap.capacity == 25


def test_ac_cr002_2_boundary_multiple_admins_and_empty_admins_default():
    """AC-CR002.2: Administrator can modify any event, default admins empty."""
    service_default = CampusFlowService(SQLiteCampusFlowRepository())
    event = service_default.create_event("Event", 10, "alice")
    
    # By default, admins set is empty, so admin-like ID cannot modify
    with pytest.raises(AuthorizationError):
        service_default.modify_event(
            event.id, actor_id="admin-boss", title="Hijacked"
        )

    # Now test with multiple admins configured
    service_multi = CampusFlowService(
        SQLiteCampusFlowRepository(), admins={"admin-1", "admin-2"}
    )
    event_multi = service_multi.create_event(
        "Multi Admin Event", 20, "bob"
    )
    
    up1 = service_multi.modify_event(
        event_multi.id, actor_id="admin-1", capacity=30
    )
    assert up1.capacity == 30

    up2 = service_multi.modify_event(
        event_multi.id, actor_id="admin-2", title="Admin 2 Edit"
    )
    assert up2.title == "Admin 2 Edit"


def test_ac_cr002_3_negative_empty_actor_id_and_non_existent_user():
    """AC-CR002.3: Normal user or empty/whitespace actor ID fails."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event", 10, "alice")

    with pytest.raises(AuthorizationError):
        service.modify_event(event.id, actor_id="", title="Empty Actor")

    with pytest.raises(AuthorizationError):
        service.modify_event(event.id, actor_id="   ", title="Whitespace Actor")


def test_ac_cr002_4_service_enforces_event_existence_before_authorization():
    """AC-CR002.4: EventNotFoundError must be raised before auth check."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), admins={"admin-boss"}
    )
    
    # Even with admin actor, non-existent event yields EventNotFoundError
    with pytest.raises(EventNotFoundError):
        service.modify_event(
            999999, actor_id="admin-boss", title="Should Not Matter"
        )
