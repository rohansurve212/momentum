import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Pause(TimestampMixin, Base):
    """A pause is active while `cleared_at` is NULL."""

    __tablename__ = "pauses"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('readiness', 'safety_flag', 'travel', 'user_choice')", name="reason"
        ),
        CheckConstraint(
            "cleared_at IS NULL OR cleared_at >= started_at", name="cleared_after_started"
        ),
        Index(
            "uq_pauses_user_id_active",
            "user_id",
            unique=True,
            postgresql_where=text("cleared_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    reason: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    cleared_at: Mapped[datetime | None]
