import csv
import io

from .errors import (
    AuthorizationError,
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
        priority_users: set[str] | None = None,
    ) -> None:
        self.repository = repository
        self.admins: set[str] = set(admins) if admins is not None else set()
        self.priority_users: set[str] = set(priority_users) if priority_users is not None else set()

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

        active_count = self.repository.count_registrations(event_id)
        if new_capacity < active_count:
            raise InvalidEventError(
                f"capacity {new_capacity} cannot be lowered "
                f"below active registrations count {active_count}"
            )

        with self.repository.connection:
            updated_event = self.repository.update_event(
                event_id, new_title.strip(), new_capacity, commit=False
            )
            if capacity is not None and capacity > event.capacity:
                while True:
                    current_active = self.repository.count_registrations(event_id)
                    if current_active >= new_capacity:
                        break
                    waitlisted = self.repository.list_waitlisted(event_id)
                    if not waitlisted:
                        break
                    to_promote = None
                    for w in waitlisted:
                        if w.user_id in self.priority_users:
                            to_promote = w
                            break
                    if to_promote is None:
                        to_promote = waitlisted[0]

                    self.repository.update_registration_status(
                        event_id, to_promote.user_id, "ACTIVE", commit=False
                    )
            return updated_event

    def list_events(self):
        return self.repository.list_events()

    def export_registrations_csv(self, event_id: int, actor_id: str) -> str:
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")
        if actor_id != event.owner_id and actor_id not in self.admins:
            raise AuthorizationError(
                f"user {actor_id!r} is not authorized to export registrations for event {event_id}"
            )
        registrations = self.repository.list_registrations(event_id)
        active_regs = [r for r in registrations if r.status == "ACTIVE"]

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["event_id", "user_id", "status"])
        for reg in active_regs:
            uid = reg.user_id
            if uid and uid[0] in ("=", "+", "-", "@"):
                uid = "'" + uid
            writer.writerow([reg.event_id, uid, reg.status])
        return output.getvalue()

    def register(self, event_id: int, user_id: str):
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")
        if self.repository.has_registration(event_id, user_id):
            raise DuplicateRegistrationError(
                f"user {user_id!r} is already registered for event {event_id}"
            )
        status = "ACTIVE"
        if self.repository.count_registrations(event_id) >= event.capacity:
            status = "WAITLISTED"
        return self.repository.add_registration(event_id, user_id, status=status)

    def cancel(self, event_id: int, user_id: str) -> None:
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")
        reg = self.repository.get_registration(event_id, user_id)
        if reg is None:
            raise RegistrationNotFoundError(
                f"user {user_id!r} is not registered for event {event_id}"
            )

        with self.repository.connection:
            self.repository.remove_registration(event_id, user_id, commit=False)
            if reg.status == "ACTIVE":
                first_waitlisted = self.repository.find_first_waitlisted(event_id)
                if first_waitlisted is not None:
                    # Priority logic: find first waitlisted user who is in priority_users
                    # list_waitlisted returns registrations in ascending order by id (arrival time).
                    waitlisted = self.repository.list_waitlisted(event_id)
                    to_promote = None
                    for w in waitlisted:
                        if w.user_id in self.priority_users:
                            to_promote = w
                            break
                    if to_promote is None:
                        to_promote = first_waitlisted

                    self.repository.update_registration_status(
                        event_id, to_promote.user_id, "ACTIVE", commit=False
                    )
