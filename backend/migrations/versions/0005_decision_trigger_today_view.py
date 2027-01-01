"""Allow decisions triggered by the today view

Downgrading fails while `today_view` decisions exist: they are history, so none are deleted.

Revision ID: 0005_decision_trigger_today_view
Revises: 0004_plans_checkins_decisions
Create Date: 2027-01-02

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005_decision_trigger_today_view"
down_revision: str | None = "0004_plans_checkins_decisions"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _replace_trigger_check(condition: str) -> None:
    name = op.f("ck_decisions_trigger_type")
    op.drop_constraint(name, "decisions", type_="check")
    op.create_check_constraint(name, "decisions", condition)


def upgrade() -> None:
    _replace_trigger_check("trigger_type IN ('checkin', 'scheduled_point', 'today_view')")


def downgrade() -> None:
    _replace_trigger_check("trigger_type IN ('checkin', 'scheduled_point')")
