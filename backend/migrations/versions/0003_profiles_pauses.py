"""Add profiles and pauses

Revision ID: 0003_profiles_pauses
Revises: 0002_users_sessions
Create Date: 2026-12-25

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_profiles_pauses"
down_revision: str | None = "0002_users_sessions"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _timestamp(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("goal", sa.Text(), nullable=True),
        sa.Column("activities", postgresql.JSONB(), nullable=False),
        sa.Column("preferred_days", postgresql.JSONB(), nullable=False),
        sa.Column("default_window_start", sa.Time(), nullable=False),
        sa.Column("default_window_end", sa.Time(), nullable=False),
        sa.Column(
            "day_windows",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("realistic_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("fallback_activity", sa.Text(), nullable=False),
        sa.Column(
            "fallback_minutes", sa.SmallInteger(), server_default=sa.text("10"), nullable=False
        ),
        sa.Column(
            "weekly_change_rule",
            sa.Text(),
            server_default=sa.text("'no_increase_below_60pct'"),
            nullable=False,
        ),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_profiles")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "goal IN ('routine', 'energy', 'active_ageing', 'keep_up_family', 'less_stress')",
            name=op.f("ck_profiles_goal"),
        ),
        sa.CheckConstraint(
            "CASE WHEN jsonb_typeof(activities) = 'array' "
            "THEN jsonb_array_length(activities) BETWEEN 1 AND 8 ELSE false END",
            name=op.f("ck_profiles_activities_array"),
        ),
        sa.CheckConstraint(
            "CASE WHEN jsonb_typeof(preferred_days) = 'array' "
            "THEN jsonb_array_length(preferred_days) BETWEEN 1 AND 7 ELSE false END",
            name=op.f("ck_profiles_preferred_days_array"),
        ),
        sa.CheckConstraint(
            "default_window_end > default_window_start",
            name=op.f("ck_profiles_default_window_order"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(day_windows) = 'object'", name=op.f("ck_profiles_day_windows_object")
        ),
        sa.CheckConstraint(
            "realistic_minutes IN (10, 15, 20, 30, 45)",
            name=op.f("ck_profiles_realistic_minutes"),
        ),
        sa.CheckConstraint(
            "fallback_minutes BETWEEN 5 AND 30", name=op.f("ck_profiles_fallback_minutes")
        ),
        sa.CheckConstraint(
            "weekly_change_rule IN ('no_increase_below_60pct')",
            name=op.f("ck_profiles_weekly_change_rule"),
        ),
    )
    op.create_table(
        "pauses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        _timestamp("started_at"),
        sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pauses")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_pauses_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "reason IN ('readiness', 'safety_flag', 'travel', 'user_choice')",
            name=op.f("ck_pauses_reason"),
        ),
        sa.CheckConstraint(
            "cleared_at IS NULL OR cleared_at >= started_at",
            name=op.f("ck_pauses_cleared_after_started"),
        ),
    )
    op.create_index(op.f("ix_pauses_user_id"), "pauses", ["user_id"])
    op.create_index(
        "uq_pauses_user_id_active",
        "pauses",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("cleared_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("pauses")
    op.drop_table("profiles")
