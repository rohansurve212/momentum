import uuid
from datetime import date, time

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class PlannedAction(TimestampMixin, Base):
    """One day's action. The current plan is the user's highest `plan_version`."""

    __tablename__ = "planned_actions"
    __table_args__ = (
        CheckConstraint("plan_version >= 1", name="plan_version_positive"),
        CheckConstraint("window_end > window_start", name="window_order"),
        CheckConstraint("planned_minutes BETWEEN 5 AND 180", name="planned_minutes"),
        CheckConstraint(
            "status IN ('planned', 'done', 'shortened', 'rescheduled', 'rest', 'skipped', "
            "'unknown')",
            name="status",
        ),
        UniqueConstraint("user_id", "plan_version", "local_date"),
        Index("ix_planned_actions_user_id_local_date", "user_id", "local_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    plan_version: Mapped[int]
    local_date: Mapped[date]
    window_start: Mapped[time]
    window_end: Mapped[time]
    activity: Mapped[str]
    planned_minutes: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(server_default=text("'planned'"))
