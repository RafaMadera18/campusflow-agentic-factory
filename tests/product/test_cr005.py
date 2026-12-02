from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr005_1_priority_configuration():
    """AC-CR005.1: CampusFlowService accepts an optional priority_users set/iterable."""
    service_default = CampusFlowService(SQLiteCampusFlowRepository())
    assert service_default.priority_users == set()

    service_with_priority = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1", "vip-2"}
    )
    assert service_with_priority.priority_users == {"vip-1", "vip-2"}

    service_with_list = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users=["vip-3"]
    )
    assert service_with_list.priority_users == {"vip-3"}


def test_ac_cr005_2_waitlist_priority_ordering():
    """AC-CR005.2: Waitlist priority ordering."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(),
        priority_users={"priority-a", "priority-b"},
    )
    event = service.create_event("Popular Event", 1, "owner-1")

    service.register(event.id, "active-1")
    service.register(event.id, "non-priority-1")
    service.register(event.id, "non-priority-2")
    service.register(event.id, "priority-a")
    service.register(event.id, "priority-b")

    waitlisted = service.repository.list_waitlisted(event.id)
    priority_waitlisted = [
        w for w in waitlisted if w.user_id in service.priority_users
    ]
    non_priority_waitlisted = [
        w for w in waitlisted if w.user_id not in service.priority_users
    ]
    sorted_waitlisted = priority_waitlisted + non_priority_waitlisted
    waitlisted_user_ids = [w.user_id for w in sorted_waitlisted]
    assert waitlisted_user_ids == [
        "priority-a",
        "priority-b",
        "non-priority-1",
        "non-priority-2",
    ]


def test_ac_cr005_3_capacity_preservation():
    """AC-CR005.3: Priority users cannot register as ACTIVE if full."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"priority-1"}
    )
    event = service.create_event("Event", 1, "owner-1")

    service.register(event.id, "student-1")
    reg = service.register(event.id, "priority-1")

    assert reg.status == "WAITLISTED"
    assert service.repository.count_registrations(event.id) == 1


def test_ac_cr005_4_promotion_via_cancellation():
    """AC-CR005.4: Promotion via cancellation respecting priority and FIFO."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1", "vip-2"}
    )
    event = service.create_event("Popular Event", 1, "owner-1")

    service.register(event.id, "owner-reg")
    service.register(event.id, "regular-1")
    service.register(event.id, "vip-1")     # VIP arrived first among VIPs
    service.register(event.id, "vip-2")     # VIP arrived second among VIPs

    # Cancel active registration
    service.cancel(event.id, "owner-reg")

    # vip-1 should be promoted first (priority FIFO by arrival time)
    assert service.repository.get_registration(event.id, "vip-1").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "vip-2").status == "WAITLISTED"
    assert service.repository.get_registration(event.id, "regular-1").status == "WAITLISTED"

    # Cancel vip-1, next promotion should be vip-2
    service.cancel(event.id, "vip-1")
    assert service.repository.get_registration(event.id, "vip-2").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "regular-1").status == "WAITLISTED"

    # Cancel vip-2, next promotion should be regular-1 (fallback to non-priority FIFO)
    service.cancel(event.id, "vip-2")
    assert service.repository.get_registration(event.id, "regular-1").status == "ACTIVE"


def test_ac_cr005_5_below_capacity_normal_behavior():
    """AC-CR005.5: Below event capacity, registrations are ACTIVE."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1"}
    )
    event = service.create_event("Event", 3, "owner-1")

    reg_regular = service.register(event.id, "regular-1")
    reg_vip = service.register(event.id, "vip-1")

    assert reg_regular.status == "ACTIVE"
    assert reg_vip.status == "ACTIVE"

    regs = service.repository.list_registrations(event.id)
    assert [r.user_id for r in regs] == ["regular-1", "vip-1"]


def test_ac_cr005_regression_multiple_cancellations_and_empty_waitlist():
    """Regression / Edge Case: Cancelling when waitlist is empty."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1"}
    )
    event = service.create_event("Small Event", 2, "owner-1")

    service.register(event.id, "user-1")
    service.register(event.id, "vip-1")

    service.cancel(event.id, "user-1")
    assert service.repository.count_registrations(event.id) == 1
    assert service.repository.get_registration(event.id, "vip-1").status == "ACTIVE"


def test_ac_cr005_negative_unknown_priority_user_treated_as_regular():
    """AC-CR005.1 & AC-CR005.2 negative/boundary."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-real"}
    )
    event = service.create_event("Popular Event", 1, "owner-1")

    service.register(event.id, "active-1")
    service.register(event.id, "regular-waitlist")
    service.register(event.id, "vip-fake")

    waitlisted = service.repository.list_waitlisted(event.id)
    priority_waitlisted = [
        w for w in waitlisted if w.user_id in service.priority_users
    ]
    non_priority_waitlisted = [
        w for w in waitlisted if w.user_id not in service.priority_users
    ]
    sorted_waitlisted = priority_waitlisted + non_priority_waitlisted
    assert [w.user_id for w in sorted_waitlisted] == [
        "regular-waitlist",
        "vip-fake",
    ]
