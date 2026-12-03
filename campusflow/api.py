import os

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

from .errors import (
    AuthorizationError,
    CampusFlowError,
    DuplicateRegistrationError,
    EventNotFoundError,
    InvalidEventError,
    RegistrationNotFoundError,
)
from .repository import SQLiteCampusFlowRepository
from .service import CampusFlowService

app = FastAPI(title="CampusFlow", version="0.1.0")
repo = SQLiteCampusFlowRepository("campusflow.db")

_admins_env = os.environ.get("CAMPUSFLOW_ADMINS", "")
_admins = {u.strip() for u in _admins_env.split(",") if u.strip()}

_priority_env = os.environ.get("CAMPUSFLOW_PRIORITY_USERS", "")
_priority_users = {u.strip() for u in _priority_env.split(",") if u.strip()}

service = CampusFlowService(repo, admins=_admins, priority_users=_priority_users)


class EventCreate(BaseModel):
    title: str
    capacity: int = Field(gt=0)
    owner_id: str


class EventUpdate(BaseModel):
    title: str | None = None
    capacity: int | None = Field(default=None, gt=0)


class RegistrationCreate(BaseModel):
    user_id: str


@app.get("/events")
def list_events():
    return service.list_events()


@app.post("/events", status_code=201)
def create_event(payload: EventCreate):
    return service.create_event(payload.title, payload.capacity, payload.owner_id)


@app.patch("/events/{event_id}")
def modify_event(
    event_id: int,
    payload: EventUpdate,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    if not x_user_id:
        raise HTTPException(400, "X-User-Id header is required")
    try:
        return service.modify_event(
            event_id=event_id,
            actor_id=x_user_id,
            title=payload.title,
            capacity=payload.capacity,
        )
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AuthorizationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except InvalidEventError as exc:
        raise HTTPException(400, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/events/{event_id}/registrations", status_code=201)
def register(event_id: int, payload: RegistrationCreate):
    try:
        return service.register(event_id, payload.user_id)
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except DuplicateRegistrationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/events/{event_id}/registrations/{user_id}", status_code=204)
def cancel(event_id: int, user_id: str):
    try:
        service.cancel(event_id, user_id)
    except (EventNotFoundError, RegistrationNotFoundError) as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/events/{event_id}/registrations/export")
def export_registrations_csv(
    event_id: int,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    if not x_user_id:
        raise HTTPException(400, "X-User-Id header is required")
    try:
        csv_data = service.export_registrations_csv(event_id=event_id, actor_id=x_user_id)
        return Response(content=csv_data, media_type="text/csv")
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AuthorizationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc
