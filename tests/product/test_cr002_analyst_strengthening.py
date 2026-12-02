import pytest

from campusflow.errors import AuthorizationError, EventNotFoundError, InvalidEventError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr002_1_owner_can_modify_own_event_comprehensive():
    """AC-CR002.1: Owner can modify own event."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Original Title", 10, "owner-alice")

    # Full update
    updated = service.modify_event(
        event.id,
        actor_id="owner-alice",
        title="New Title",
        capacity=20,
    )
    assert updated.title == "New Title"
    assert updated.capacity == 20
    assert updated.owner_id == "owner-alice"

    # Partial title update
    updated_title = service.modify_event(
        event.id,
        actor_id="owner-alice",
        title="Another Title",
    )
    assert updated_title.title == "Another Title"
    assert updated_title.capacity == 20
    assert updated_title.owner_id == "owner-alice"

    # Partial capacity update
    updated_cap = service.modify_event(
        event.id,
        actor_id="owner-alice",
        capacity=30,
    )
    assert updated_cap.title == "Another Title"
    assert updated_cap.capacity == 30
    assert updated_cap.owner_id == "owner-alice"


def test_ac_cr002_2_administrator_can_modify_any_event_comprehensive():
    """AC-CR002.2: Administrator (configured via injected set) can modify any event."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), admins={"admin-boss", "admin-backup"}
    )
    # Default service with empty admin set rejects admin-boss when event doesn't exist
    service_empty = CampusFlowService(SQLiteCampusFlowRepository())
    with pytest.raises(EventNotFoundError):
        service_empty.modify_event(999, actor_id="admin-boss", title="Should Fail")

    event = service.create_event("Alice Event", 10, "owner-alice")

    # Primary admin modifies
    up1 = service.modify_event(
        event.id,
        actor_id="admin-boss",
        title="Admin Boss Edit",
    )
    assert up1.title == "Admin Boss Edit"
    assert up1.owner_id == "owner-alice"

    # Backup admin modifies
    up2 = service.modify_event(
        event.id,
        actor_id="admin-backup",
        capacity=50,
    )
    assert up2.capacity == 50
    assert up2.owner_id == "owner-alice"

    # Default service with empty admin set rejects admin-boss on existing event
    event_empty = service_empty.create_event("Other Event", 10, "bob")
    with pytest.raises(AuthorizationError):
        service_empty.modify_event(event_empty.id, actor_id="admin-boss", title="Should Fail")


def test_ac_cr002_3_another_normal_user_authorization_failure():
    """AC-CR002.3: Another normal user receives clear authorization failure."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Protected Event", 10, "owner-alice")

    with pytest.raises(AuthorizationError) as exc_info:
        service.modify_event(
            event.id,
            actor_id="intruder-bob",
            title="Unauthorized Hack",
        )
    err_msg = str(exc_info.value)
    assert "intruder-bob" in err_msg or "authorized" in err_msg


def test_ac_cr002_4_authorization_and_validation_enforced_in_service():
    """AC-CR002.4: Authorization and validation rules are strictly enforced in the Service layer."""
    service = CampusFlowService(SQLiteCampusFlowRepository(), admins={"admin-boss"})
    event = service.create_event("Base Event", 15, "owner-alice")

    # 1. EventNotFoundError raised before authorization check if event doesn't exist
    with pytest.raises(EventNotFoundError):
        service.modify_event(99999, actor_id="owner-alice", title="Ghost")
    with pytest.raises(EventNotFoundError):
        service.modify_event(99999, actor_id="admin-boss", title="Ghost")

    # 2. Authorization check enforced in service for normal non-owner user
    with pytest.raises(AuthorizationError):
        service.modify_event(event.id, actor_id="random-user", title="Edit")

    # 3. Reuses create_event validation rules (empty title, whitespace title, capacity <= 0)
    with pytest.raises(InvalidEventError):
        service.modify_event(event.id, actor_id="owner-alice", title="")
    with pytest.raises(InvalidEventError):
        service.modify_event(event.id, actor_id="owner-alice", title="   ")
    with pytest.raises(InvalidEventError):
        service.modify_event(event.id, actor_id="owner-alice", capacity=0)
    with pytest.raises(InvalidEventError):
        service.modify_event(event.id, actor_id="owner-alice", capacity=-10)

    # 4. Admin modification succeeds and preserves original owner_id
    admin_up = service.modify_event(
        event.id,
        actor_id="admin-boss",
        title="Admin Override",
        capacity=100,
    )
    assert admin_up.owner_id == "owner-alice"
    assert admin_up.title == "Admin Override"
    assert admin_up.capacity == 100
