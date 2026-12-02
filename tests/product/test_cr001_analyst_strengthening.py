"""Negative, boundary, and regression tests for CR-001 (Event Waitlist).
Traceability mapped to Acceptance Criteria AC-CR001.1 through AC-CR001.5.
"""

import pytest

from campusflow.errors import CapacityReachedError, RegistrationNotFoundError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr001_1_below_capacity_remains_active():
    """AC-CR001.1: Registration below capacity remains active."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Workshop", 3, "owner-1")
    reg = service.register(event.id, "user-1")
    assert reg.status == "ACTIVE"


def test_ac_cr001_2_full_event_waitlisted():
    """AC-CR001.2: Full event results in WAITLISTED status instead of error."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Workshop", 1, "owner-1")
    r1 = service.register(event.id, "user-1")
    assert r1.status == "ACTIVE"

    r2 = service.register(event.id, "user-2")
    assert r2.status == "WAITLISTED"


def test_ac_cr001_3_waitlist_is_fifo():
    """AC-CR001.3: Waitlist ordering is strict FIFO by registration sequence."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Workshop", 1, "owner-1")
    service.register(event.id, "user-1")  # Active
    service.register(event.id, "user-2")  # Waitlist 1
    service.register(event.id, "user-3")  # Waitlist 2

    registrations = service.repository.list_registrations(event.id)
    assert registrations[0].user_id == "user-1"
    assert registrations[0].status == "ACTIVE"
    assert registrations[1].user_id == "user-2"
    assert registrations[1].status == "WAITLISTED"
    assert registrations[2].user_id == "user-3"
    assert registrations[2].status == "WAITLISTED"


def test_ac_cr001_4_cancellation_promotes_first_waiting_user():
    """AC-CR001.4: Cancelling active participant promotes the earliest WAITLISTED user.
    Cancelling a WAITLISTED user does not promote anyone.
    """
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Workshop", 1, "owner-1")
    service.register(event.id, "user-1")
    service.register(event.id, "user-2")
    service.register(event.id, "user-3")

    # Cancel active user-1; user-2 should be promoted
    service.cancel(event.id, "user-1")
    assert service.repository.get_registration(event.id, "user-2").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "user-3").status == "WAITLISTED"

    # Cancel waitlisted user-3; no further promotion occurs
    service.cancel(event.id, "user-3")
    assert service.repository.get_registration(event.id, "user-3") is None
    assert service.repository.get_registration(event.id, "user-2").status == "ACTIVE"


def test_ac_cr001_5_baseline_regression_protection():
    """AC-CR001.5: Baseline event creation, retrieval, and standard cancellation do not regress."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Standard Lecture", 10, "owner-99")
    assert event.title == "Standard Lecture"
    assert event.capacity == 10
    assert service.repository.get_event(event.id) is not None

    reg = service.register(event.id, "attendee-1")
    assert reg.status == "ACTIVE"
    service.cancel(event.id, "attendee-1")
    assert not service.repository.has_registration(event.id, "attendee-1")


def test_negative_cancel_nonexistent_registration():
    """Negative test: Cancelling non-existent registration raises RegistrationNotFoundError."""
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Event", 5, "owner-1")
    with pytest.raises(RegistrationNotFoundError):
        service.cancel(event.id, "ghost-user")


def test_capacity_reached_error_exception_class_preserved():
    """Regression check: CapacityReachedError remains defined for backward compatibility."""
    assert issubclass(CapacityReachedError, Exception)
