import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class Decision(CreatedAtMixin, Base):
    """Append-only: the app never updates a row."""

    __tablename__ = "decisions"
    __table_args__ = (
        CheckConstraint(
            "trigger_type IN ('checkin', 'scheduled_point', 'today_view')", name="trigger_type"
        ),
        CheckConstraint(
            "action IN ('pause', 'no_action', 'offer_shorter', 'offer_reschedule', "
            "'offer_restart', 'remind_plan')",
            name="action",
        ),
        Index("ix_decisions_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    trigger_type: Mapped[str]
    checkin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("checkins.id", ondelete="SET NULL"), index=True
    )
    planned_action_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("planned_actions.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str]
    reason_code: Mapped[str]
    policy_version: Mapped[str]
    inputs_hash: Mapped[str]
