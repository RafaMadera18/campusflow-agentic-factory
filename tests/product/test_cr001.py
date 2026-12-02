from campusflow.errors import CapacityReachedError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr001_1_below_capacity_remains_active():
    """AC-CR001.1: Below capacity remains active."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event A", 2, "owner-1")
    reg = service.register(event.id, "student-1")
    assert reg.status == "ACTIVE"


def test_ac_cr001_2_full_event_waitlisted():
    """AC-CR001.2: Full event -> WAITLISTED."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event A", 1, "owner-1")
    service.register(event.id, "student-1")
    reg2 = service.register(event.id, "student-2")
    assert reg2.status == "WAITLISTED"


def test_ac_cr001_3_waitlist_is_fifo():
    """AC-CR001.3: Waitlist is FIFO."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event A", 1, "owner-1")
    service.register(event.id, "student-1")
    service.register(event.id, "student-2")
    service.register(event.id, "student-3")

    regs = service.repository.list_registrations(event.id)
    assert regs[0].user_id == "student-1" and regs[0].status == "ACTIVE"
    assert regs[1].user_id == "student-2" and regs[1].status == "WAITLISTED"
    assert regs[2].user_id == "student-3" and regs[2].status == "WAITLISTED"


def test_ac_cr001_4_cancellation_promotes_first_waiting_user():
    """AC-CR001.4: Cancellation promotes first waiting user (FIFO) and
    WAITLISTED cancellation does not promote.
    """
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event A", 1, "owner-1")
    service.register(event.id, "student-1")
    service.register(event.id, "student-2")
    service.register(event.id, "student-3")

    # Cancel student-1 (ACTIVE) -> student-2 should be promoted to ACTIVE
    service.cancel(event.id, "student-1")

    reg2 = service.repository.get_registration(event.id, "student-2")
    reg3 = service.repository.get_registration(event.id, "student-3")
    assert reg2.status == "ACTIVE"
    assert reg3.status == "WAITLISTED"

    # Cancelling a WAITLISTED registration (student-3) does not promote anyone further
    service.cancel(event.id, "student-3")
    assert service.repository.get_registration(event.id, "student-3") is None
    # student-2 remains active
    assert service.repository.get_registration(event.id, "student-2").status == "ACTIVE"


def test_ac_cr001_5_baseline_behavior_regression_protection():
    """AC-CR001.5: Baseline event/list behavior does not regress."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Baseline", 5, "owner-1")
    assert event.title == "Baseline"
    assert event.capacity == 5
    reg = service.register(event.id, "student-1")
    assert reg.status == "ACTIVE"
    service.cancel(event.id, "student-1")
    assert not service.repository.has_registration(event.id, "student-1")


def test_capacity_reached_error_preserved():
    """Verify that CapacityReachedError is preserved in errors module."""
    assert issubclass(CapacityReachedError, Exception)
