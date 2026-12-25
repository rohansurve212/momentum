"""Add planned_actions, checkins and decisions

Revision ID: 0004_plans_checkins_decisions
Revises: 0003_profiles_pauses
Create Date: 2026-12-25

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_plans_checkins_decisions"
down_revision: str | None = "0003_profiles_pauses"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _timestamp(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "planned_actions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("plan_version", sa.Integer(), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("window_start", sa.Time(), nullable=False),
        sa.Column("window_end", sa.Time(), nullable=False),
        sa.Column("activity", sa.Text(), nullable=False),
        sa.Column("planned_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'planned'"), nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_planned_actions")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_planned_actions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "user_id",
            "plan_version",
            "local_date",
            name=op.f("uq_planned_actions_user_id_plan_version_local_date"),
        ),
        sa.CheckConstraint(
            "plan_version >= 1", name=op.f("ck_planned_actions_plan_version_positive")
        ),
        sa.CheckConstraint(
            "window_end > window_start", name=op.f("ck_planned_actions_window_order")
        ),
        sa.CheckConstraint(
            "planned_minutes BETWEEN 5 AND 180", name=op.f("ck_planned_actions_planned_minutes")
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'done', 'shortened', 'rescheduled', 'rest', 'skipped', "
            "'unknown')",
            name=op.f("ck_planned_actions_status"),
        ),
    )
    op.create_index(
        op.f("ix_planned_actions_user_id_local_date"),
        "planned_actions",
        ["user_id", "local_date"],
    )

    op.create_table(
        "checkins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("planned_action_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("response", sa.Text(), nullable=True),
        sa.Column("actual_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        _timestamp("created_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checkins")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_checkins_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["planned_action_id"],
            ["planned_actions.id"],
            name=op.f("fk_checkins_planned_action_id_planned_actions"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "source IN ('button', 'email_link', 'push_link', 'text', 'mcp')",
            name=op.f("ck_checkins_source"),
        ),
        sa.CheckConstraint(
            "response IN ('done', 'shorter', 'later', 'rest', 'not_now')",
            name=op.f("ck_checkins_response"),
        ),
        sa.CheckConstraint(
            "actual_minutes BETWEEN 0 AND 300", name=op.f("ck_checkins_actual_minutes")
        ),
    )
    op.create_index(op.f("ix_checkins_user_id_created_at"), "checkins", ["user_id", "created_at"])
    op.create_index(op.f("ix_checkins_planned_action_id"), "checkins", ["planned_action_id"])

    op.create_table(
        "decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("trigger_type", sa.Text(), nullable=False),
        sa.Column("checkin_id", sa.Uuid(), nullable=True),
        sa.Column("planned_action_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("reason_code", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column("inputs_hash", sa.Text(), nullable=False),
        _timestamp("created_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decisions")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_decisions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["checkin_id"],
            ["checkins.id"],
            name=op.f("fk_decisions_checkin_id_checkins"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["planned_action_id"],
            ["planned_actions.id"],
            name=op.f("fk_decisions_planned_action_id_planned_actions"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "trigger_type IN ('checkin', 'scheduled_point')",
            name=op.f("ck_decisions_trigger_type"),
        ),
        sa.CheckConstraint(
            "action IN ('pause', 'no_action', 'offer_shorter', 'offer_reschedule', "
            "'offer_restart', 'remind_plan')",
            name=op.f("ck_decisions_action"),
        ),
    )
    op.create_index(op.f("ix_decisions_user_id_created_at"), "decisions", ["user_id", "created_at"])
    op.create_index(op.f("ix_decisions_checkin_id"), "decisions", ["checkin_id"])
    op.create_index(op.f("ix_decisions_planned_action_id"), "decisions", ["planned_action_id"])


def downgrade() -> None:
    op.drop_table("decisions")
    op.drop_table("checkins")
    op.drop_table("planned_actions")
