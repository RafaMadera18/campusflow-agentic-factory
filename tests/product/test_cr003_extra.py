import pytest

from campusflow.errors import DuplicateRegistrationError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr003_1_first_registration_succeeds():
    """AC-CR003.1: First registration succeeds."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Test Event", 5, "owner-1")
    reg = service.register(event.id, "user-1")
    assert reg.user_id == "user-1"
    assert service.repository.has_registration(event.id, "user-1") is True


def test_ac_cr003_2_duplicate_registration_is_rejected():
    """AC-CR003.2: Duplicate registration is rejected clearly with DuplicateRegistrationError."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Test Event", 5, "owner-1")
    service.register(event.id, "user-1")
    with pytest.raises(DuplicateRegistrationError):
        service.register(event.id, "user-1")


def test_ac_cr003_3_different_users_can_register():
    """AC-CR003.3: Different users can still register for the same event."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Test Event", 5, "owner-1")
    reg1 = service.register(event.id, "user-1")
    reg2 = service.register(event.id, "user-2")
    assert reg1.user_id == "user-1"
    assert reg2.user_id == "user-2"
    assert len(service.repository.list_registrations(event.id)) == 2
