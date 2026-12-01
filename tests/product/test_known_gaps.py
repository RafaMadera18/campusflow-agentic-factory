import pytest

from campusflow.errors import DuplicateRegistrationError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_duplicate_registration_is_rejected():
    """AC-CR003.1, AC-CR003.2, AC-CR003.3, AC-CR003.4:
    regression test for duplicate registration.
    """
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Popular Event", 3, "owner-1")
    reg1 = service.register(event.id, "student-1")
    assert reg1.user_id == "student-1"

    with pytest.raises(DuplicateRegistrationError):
        service.register(event.id, "student-1")

    # Different users can still register (AC-CR003.3)
    reg2 = service.register(event.id, "student-2")
    assert reg2.user_id == "student-2"

    assert len(service.repository.list_registrations(event.id)) == 2
