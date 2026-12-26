import uuid

from pydantic import BaseModel, ConfigDict


class SessionUser(BaseModel):
    """The signed-in user. Deliberately holds nothing about the session itself."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    email: str
    display_name: str | None
    onboarding_step: str


class SessionLookup(BaseModel):
    user: SessionUser
    refreshed: bool


class MeResponse(SessionUser):
    is_paused: bool
