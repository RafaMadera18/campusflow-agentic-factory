from .errors import (
    AuthorizationError,
    CapacityReachedError,
    DuplicateRegistrationError,
    EventNotFoundError,
    InvalidEventError,
    RegistrationNotFoundError,
)
from .repository import SQLiteCampusFlowRepository


class CampusFlowService:
    def __init__(
        self,
        repository: SQLiteCampusFlowRepository,
        admins: set[str] | None = None,
    ) -> None:
        self.repository = repository
        self.admins: set[str] = set(admins) if admins is not None else set()

    def create_event(self, title: str, capacity: int, owner_id: str):
        if not title.strip():
            raise InvalidEventError("title is required")
        if capacity <= 0:
            raise InvalidEventError("capacity must be greater than zero")
        if not owner_id.strip():
            raise InvalidEventError("owner_id is required")
        return self.repository.create_event(
            title.strip(), capacity, owner_id.strip()
        )

    def modify_event(
        self,
        event_id: int,
        actor_id: str,
        title: str | None = None,
        capacity: int | None = None,
    ):
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")

        if actor_id != event.owner_id and actor_id not in self.admins:
            raise AuthorizationError(
                f"user {actor_id!r} is not authorized to modify event {event_id}"
            )

        new_title = title if title is not None else event.title
        new_capacity = capacity if capacity is not None else event.capacity

        if not new_title.strip():
            raise InvalidEventError("title is required")
        if new_capacity <= 0:
            raise InvalidEventError("capacity must be greater than zero")

        return self.repository.update_event(
            event_id, new_title.strip(), new_capacity
        )

    def list_events(self):
        return self.repository.list_events()

    def register(self, event_id: int, user_id: str):
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")
        if self.repository.has_registration(event_id, user_id):
            raise DuplicateRegistrationError(
                f"user {user_id!r} is already registered for event {event_id}"
            )
        if self.repository.count_registrations(event_id) >= event.capacity:
            raise CapacityReachedError(f"event {event_id} is full")
        return self.repository.add_registration(event_id, user_id)

    def cancel(self, event_id: int, user_id: str) -> None:
        if self.repository.get_event(event_id) is None:
            raise EventNotFoundError(f"event {event_id} not found")
        if not self.repository.remove_registration(event_id, user_id):
            raise RegistrationNotFoundError(
                f"user {user_id!r} is not registered for event {event_id}"
            )
