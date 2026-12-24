import uuid
from datetime import time
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


def _array_length_check(column: str, maximum: int) -> str:
    # CASE, not AND: Postgres may evaluate the length of a non-array and raise instead.
    return (
        f"CASE WHEN jsonb_typeof({column}) = 'array' "
        f"THEN jsonb_array_length({column}) BETWEEN 1 AND {maximum} ELSE false END"
    )


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(
            "goal IN ('routine', 'energy', 'active_ageing', 'keep_up_family', 'less_stress')",
            name="goal",
        ),
        CheckConstraint(_array_length_check("activities", 8), name="activities_array"),
        CheckConstraint(_array_length_check("preferred_days", 7), name="preferred_days_array"),
        CheckConstraint("default_window_end > default_window_start", name="default_window_order"),
        CheckConstraint("jsonb_typeof(day_windows) = 'object'", name="day_windows_object"),
        CheckConstraint("realistic_minutes IN (10, 15, 20, 30, 45)", name="realistic_minutes"),
        CheckConstraint("fallback_minutes BETWEEN 5 AND 30", name="fallback_minutes"),
        CheckConstraint(
            "weekly_change_rule IN ('no_increase_below_60pct')", name="weekly_change_rule"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    goal: Mapped[str | None]
    # none_as_null: Python None becomes SQL NULL (so NOT NULL applies), not JSON null.
    activities: Mapped[list[str]] = mapped_column(JSONB(none_as_null=True))
    preferred_days: Mapped[list[int]] = mapped_column(JSONB(none_as_null=True))
    default_window_start: Mapped[time]
    default_window_end: Mapped[time]
    day_windows: Mapped[dict[str, Any]] = mapped_column(
        JSONB(none_as_null=True), server_default=text("'{}'::jsonb")
    )
    realistic_minutes: Mapped[int] = mapped_column(SmallInteger)
    fallback_activity: Mapped[str]
    fallback_minutes: Mapped[int] = mapped_column(SmallInteger, server_default=text("10"))
    weekly_change_rule: Mapped[str] = mapped_column(
        server_default=text("'no_increase_below_60pct'")
    )
