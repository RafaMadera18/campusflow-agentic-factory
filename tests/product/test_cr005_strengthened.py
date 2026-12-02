from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_ac_cr005_4_promotion_fifo_priority_only():
    """AC-CR005.4: Ensure priority users are promoted based on FIFO within their group."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1", "vip-2", "vip-3"}
    )
    event = service.create_event("Popular Event", 1, "owner-1")

    service.register(event.id, "owner-1")
    service.register(event.id, "vip-1")  # Arrived 1st
    service.register(event.id, "vip-2")  # Arrived 2nd
    service.register(event.id, "vip-3")  # Arrived 3rd

    # Cancel active
    service.cancel(event.id, "owner-1")

    # vip-1 should be promoted first as they were the first priority user to join
    assert service.repository.get_registration(event.id, "vip-1").status == "ACTIVE"

    service.cancel(event.id, "vip-1")
    # vip-2 should be promoted next
    assert service.repository.get_registration(event.id, "vip-2").status == "ACTIVE"

    service.cancel(event.id, "vip-2")
    # vip-3 should be promoted last
    assert service.repository.get_registration(event.id, "vip-3").status == "ACTIVE"


def test_ac_cr005_4_promotion_fifo_mixed_group():
    """AC-CR005.4: Ensure priority users are promoted, then non-priority."""
    service = CampusFlowService(
        SQLiteCampusFlowRepository(), priority_users={"vip-1"}
    )
    event = service.create_event("Popular Event", 1, "owner-1")

    service.register(event.id, "owner-1")
    service.register(event.id, "reg-1")  # Arrived 1st
    service.register(event.id, "vip-1")  # Arrived 2nd

    # Cancel active
    service.cancel(event.id, "owner-1")

    # vip-1 should be promoted first despite arriving later
    assert service.repository.get_registration(event.id, "vip-1").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "reg-1").status == "WAITLISTED"

    # Cancel vip-1
    service.cancel(event.id, "vip-1")
    
    # reg-1 promoted
    assert service.repository.get_registration(event.id, "reg-1").status == "ACTIVE"
