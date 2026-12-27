import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SignInFailure = Literal["email_not_verified", "not_invited", "account_conflict"]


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


class GoogleIdentity(BaseModel):
    """Claims from a validated Google ID token."""

    sub: str = Field(min_length=1, repr=False)
    email: str = Field(min_length=1, repr=False)
    email_verified: bool
    display_name: str | None = Field(default=None, repr=False)


class SignInResult(BaseModel):
    """Either a new session token or the reason there is none."""

    token: str | None = Field(default=None, repr=False)
    failure: SignInFailure | None = None
