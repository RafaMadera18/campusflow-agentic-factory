import pytest

from campusflow.errors import (
    EventNotFoundError,
    InvalidEventError,
    RegistrationNotFoundError,
)
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())


def test_create_and_list_event(service):
    event = service.create_event("AI Meetup", 2, "prof-1")
    assert event.id == 1
    assert service.list_events() == [event]


def test_event_capacity_must_be_positive(service):
    with pytest.raises(InvalidEventError):
        service.create_event("Invalid", 0, "prof-1")


def test_register_when_space_is_available(service):
    event = service.create_event("Bachata Tech", 2, "owner-1")
    registration = service.register(event.id, "student-1")
    assert registration.user_id == "student-1"


def test_registration_rejects_unknown_event(service):
    with pytest.raises(EventNotFoundError):
        service.register(999, "student-1")


def test_registration_rejects_when_event_is_full(service):
    event = service.create_event("Small Event", 1, "owner-1")
    reg1 = service.register(event.id, "student-1")
    assert reg1.status == "ACTIVE"
    reg2 = service.register(event.id, "student-2")
    assert reg2.status == "WAITLISTED"


def test_cancel_existing_registration(service):
    event = service.create_event("Workshop", 2, "owner-1")
    service.register(event.id, "student-1")
    service.cancel(event.id, "student-1")
    assert not service.repository.has_registration(event.id, "student-1")


def test_cancel_missing_registration_is_clear(service):
    event = service.create_event("Workshop", 2, "owner-1")
    with pytest.raises(RegistrationNotFoundError):
        service.cancel(event.id, "student-1")


def test_hf_01_atomic_cancellation_and_promotion_rollback_on_failure(service):
    """Regression test for HF-01: Cancellation and promotion must be atomic in a single transaction.
    If promotion fails (e.g. simulated failure or invalid state), the removal of the cancelled
    registration should be rolled back as part of the transaction.
    """
    event = service.create_event("Atomic Event", 1, "owner-1")
    service.register(event.id, "student-1")
    service.register(event.id, "student-2")

    # Monkeypatch update_registration_status to raise an exception
    # simulating failure during promotion
    original_update = service.repository.update_registration_status
    def failing_update(*args, **kwargs):
        raise RuntimeError("Simulated promotion failure")
    service.repository.update_registration_status = failing_update

    with pytest.raises(RuntimeError, match="Simulated promotion failure"):
        service.cancel(event.id, "student-1")

    # Restore method
    service.repository.update_registration_status = original_update

    # Verify that due to transaction atomicity, student-1 was NOT removed (rollback occurred)
    assert service.repository.has_registration(event.id, "student-1") is True
    assert service.repository.get_registration(event.id, "student-1").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "student-2").status == "WAITLISTED"


def test_ac_cr002_1_owner_can_modify_own_event():
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Original Title", 10, "owner-alice")
    updated = service.modify_event(
        event.id,
        actor_id="owner-alice",
        title="Updated Title",
        capacity=15,
    )
    assert updated.title == "Updated Title"
    assert updated.capacity == 15
    assert updated.owner_id == "owner-alice"


def test_ac_cr002_2_administrator_can_modify_any_event():
    service = CampusFlowService(SQLiteCampusFlowRepository(), admins={"admin-boss"})
    event = service.create_event("Owner Event", 10, "owner-alice")
    updated = service.modify_event(event.id, actor_id="admin-boss", capacity=25)
    assert updated.capacity == 25
    assert updated.title == "Owner Event"
    assert updated.owner_id == "owner-alice"


def test_ac_cr002_3_another_normal_user_receives_clear_authorization_failure():
    from campusflow.errors import AuthorizationError
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Owner Event", 10, "owner-alice")
    with pytest.raises(AuthorizationError) as exc_info:
        service.modify_event(event.id, actor_id="bob-intruder", title="Hacked")
    assert "bob-intruder" in str(exc_info.value)


def test_ac_cr002_4_authorization_is_enforced_in_service_not_only_api():
    from campusflow.errors import AuthorizationError, EventNotFoundError, InvalidEventError
    service = CampusFlowService(SQLiteCampusFlowRepository(), admins={"admin-boss"})
    event = service.create_event("Event", 10, "alice")

    # 404 / EventNotFoundError if event does not exist before checking authorization
    with pytest.raises(EventNotFoundError):
        service.modify_event(9999, actor_id="alice", title="New")

    # Unauthorized service call
    with pytest.raises(AuthorizationError):
        service.modify_event(event.id, actor_id="mallory", title="New")

    # Reuses validation rules and prevents owner_id changing (owner_id stays alice)
    with pytest.raises(InvalidEventError):
        service.modify_event(event.id, actor_id="alice", title="   ")

    updated = service.modify_event(event.id, actor_id="admin-boss", title="Admin Edit")
    assert updated.owner_id == "alice"

