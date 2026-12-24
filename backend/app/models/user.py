import uuid
from datetime import datetime, time

from sqlalchemy import CheckConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "onboarding_step IN ('consent', 'readiness', 'profile', 'plan', 'complete')",
            name="onboarding_step",
        ),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint(
            "(quiet_hours_start IS NULL) = (quiet_hours_end IS NULL)",
            name="quiet_hours_paired",
        ),
        CheckConstraint("(consent_version IS NULL) = (consent_at IS NULL)", name="consent_paired"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    google_sub: Mapped[str] = mapped_column(unique=True)
    email: Mapped[str] = mapped_column(unique=True)
    display_name: Mapped[str | None]
    timezone: Mapped[str | None]
    quiet_hours_start: Mapped[time | None]
    quiet_hours_end: Mapped[time | None]
    consent_version: Mapped[str | None]
    consent_at: Mapped[datetime | None]
    onboarding_step: Mapped[str] = mapped_column(server_default=text("'consent'"))
