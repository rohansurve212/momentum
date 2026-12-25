import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class Checkin(CreatedAtMixin, Base):
    """Append-only: the app never updates a row."""

    __tablename__ = "checkins"
    __table_args__ = (
        CheckConstraint(
            "source IN ('button', 'email_link', 'push_link', 'text', 'mcp')", name="source"
        ),
        CheckConstraint(
            "response IN ('done', 'shorter', 'later', 'rest', 'not_now')", name="response"
        ),
        CheckConstraint("actual_minutes BETWEEN 0 AND 300", name="actual_minutes"),
        Index("ix_checkins_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    planned_action_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("planned_actions.id", ondelete="SET NULL"), index=True
    )
    source: Mapped[str]
    response: Mapped[str | None]
    actual_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    # User-written text: may hold anything, so never log it.
    raw_text: Mapped[str | None]
