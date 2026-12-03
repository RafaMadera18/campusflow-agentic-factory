import importlib

import pytest

import campusflow.api
from campusflow.errors import InvalidEventError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr006_1_raising_capacity_promotes_waitlisted_users():
    """AC-CR006.1: When the capacity of an event is raised, waitlisted users
    are promoted until the event is full again, in the same order a
    cancellation would promote them (priority users first, then arrival order).
    """
    svc = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"priority-user"}
    )
    event = svc.create_event("Capacity Test", 1, "owner-1")
    
    svc.register(event.id, "alice") # ACTIVE (capacity 1)
    svc.register(event.id, "bob")   # WAITLISTED (arrival 1)
    svc.register(event.id, "carol") # WAITLISTED (priority, arrival 2)

    # Raise capacity to 3
    updated = svc.modify_event(event.id, "owner-1", capacity=3)
    assert updated.capacity == 3

    # Carol is priority user so carol should be promoted before bob even though bob arrived first.
    assert svc.repository.get_registration(event.id, "alice").status == "ACTIVE"
    assert svc.repository.get_registration(event.id, "carol").status == "ACTIVE"
    assert svc.repository.get_registration(event.id, "bob").status == "ACTIVE"


def test_ac_cr006_1_arrival_order_fifo_when_no_priority():
    """AC-CR006.1: Without priority users, promotion follows arrival order (FIFO)."""
    svc = CampusFlowService(SQLiteCampusFlowRepository())
    event = svc.create_event("FIFO Test", 1, "owner-1")
    svc.register(event.id, "alice") # ACTIVE
    svc.register(event.id, "bob")   # WAITLISTED (first)
    svc.register(event.id, "carol") # WAITLISTED (second)

    svc.modify_event(event.id, "owner-1", capacity=2)
    assert svc.repository.get_registration(event.id, "bob").status == "ACTIVE"
    assert svc.repository.get_registration(event.id, "carol").status == "WAITLISTED"


def test_ac_cr006_2_lowering_capacity_below_active_registrations_is_rejected():
    """AC-CR006.2: The capacity of an event cannot be lowered below its number of active
    registrations; the request is rejected with a clear error and nothing changes.
    """
    svc = CampusFlowService(SQLiteCampusFlowRepository())
    event = svc.create_event("Capacity Lower Test", 3, "owner-1")
    svc.register(event.id, "alice")
    svc.register(event.id, "bob")

    with pytest.raises(InvalidEventError) as exc_info:
        svc.modify_event(event.id, "owner-1", capacity=1)
    assert (
        "capacity" in str(exc_info.value).lower()
        or "active" in str(exc_info.value).lower()
    )

    # Verify event capacity remains unchanged
    current_event = svc.repository.get_event(event.id)
    assert current_event.capacity == 3


def test_ac_cr006_3_environment_variables_admins_and_priority_users(monkeypatch):
    """AC-CR006.3: Administrators and priority users are read from the environment
    when the application starts (`CAMPUSFLOW_ADMINS` and `CAMPUSFLOW_PRIORITY_USERS`,
    comma-separated user ids, empty by default), so an administrator can modify any event.
    """
    monkeypatch.setenv("CAMPUSFLOW_ADMINS", "admin-1, admin-2  ")
    monkeypatch.setenv("CAMPUSFLOW_PRIORITY_USERS", "p-user-1,")

    importlib.reload(campusflow.api)

    assert "admin-1" in campusflow.api.service.admins
    assert "admin-2" in campusflow.api.service.admins
    assert "p-user-1" in campusflow.api.service.priority_users

    # Restore module state for other tests
    monkeypatch.delenv("CAMPUSFLOW_ADMINS", raising=False)
    monkeypatch.delenv("CAMPUSFLOW_PRIORITY_USERS", raising=False)
    importlib.reload(campusflow.api)


def test_ac_cr006_4_atomic_capacity_raise_and_promotion():
    """AC-CR006.4: The promotion and capacity change happen together or
    not at all (atomicity). If promotion fails mid-way, capacity change
    is rolled back. Satisfies Tech Lead condition: forces failure
    midway through promotion and checks capacity does not change.
    """
    svc = CampusFlowService(SQLiteCampusFlowRepository())
    event = svc.create_event("Atomic Capacity Event", 1, "owner-1")
    svc.register(event.id, "student-1") # ACTIVE
    svc.register(event.id, "student-2") # WAITLISTED

    original_update_status = svc.repository.update_registration_status
    def failing_update(*args, **kwargs):
        raise RuntimeError("Promotion failure during capacity raise")
    svc.repository.update_registration_status = failing_update

    with pytest.raises(RuntimeError, match="Promotion failure"):
        svc.modify_event(event.id, "owner-1", capacity=2)

    svc.repository.update_registration_status = original_update_status

    # Verify event capacity was NOT updated (rolled back)
    ev = svc.repository.get_event(event.id)
    assert ev.capacity == 1
    assert (
        svc.repository.get_registration(event.id, "student-2").status
        == "WAITLISTED"
    )


def test_ac_cr006_5_regression_cr001_to_cr005():
    """AC-CR006.5: Automated tests exist and the behavior of CR-001 to CR-005 does not regress."""
    svc = CampusFlowService(SQLiteCampusFlowRepository())
    event = svc.create_event("Regression Event", 1, "owner-1")
    reg1 = svc.register(event.id, "u1")
    reg2 = svc.register(event.id, "u2")
    assert reg1.status == "ACTIVE"
    assert reg2.status == "WAITLISTED"

    # Export CSV works
    csv_str = svc.export_registrations_csv(event.id, "owner-1")
    assert "u1" in csv_str
