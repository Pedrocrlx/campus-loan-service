"""Set loan deadlines to 48 elapsed hours after reservation."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Recalculate existing deadlines and require them for every loan."""
    op.drop_constraint("ck_loans_status_timestamps", "loans", type_="check")
    op.drop_constraint("ck_loans_duration", "loans", type_="check")
    op.execute(
        "UPDATE loans SET due_at = reserved_at + interval '48 hours' "
        "WHERE due_at IS DISTINCT FROM reserved_at + interval '48 hours'"
    )
    op.alter_column(
        "loans", "due_at", existing_type=sa.DateTime(timezone=True), nullable=False
    )
    op.create_check_constraint(
        "ck_loans_status_timestamps",
        "loans",
        "(status = 'reserved' AND collected_at IS NULL "
        "AND returned_at IS NULL) OR "
        "(status = 'collected' AND collected_at IS NOT NULL "
        "AND returned_at IS NULL) OR "
        "(status = 'returned' AND collected_at IS NOT NULL "
        "AND returned_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_loans_duration", "loans", "due_at = reserved_at + interval '48 hours'"
    )


def downgrade() -> None:
    """Restore nullable deadlines based on collection time."""
    op.drop_constraint("ck_loans_status_timestamps", "loans", type_="check")
    op.drop_constraint("ck_loans_duration", "loans", type_="check")
    op.alter_column(
        "loans", "due_at", existing_type=sa.DateTime(timezone=True), nullable=True
    )
    op.execute(
        "UPDATE loans SET due_at = collected_at + interval '48 hours' "
        "WHERE due_at IS DISTINCT FROM collected_at + interval '48 hours'"
    )
    op.create_check_constraint(
        "ck_loans_status_timestamps",
        "loans",
        "(status = 'reserved' AND collected_at IS NULL AND due_at IS NULL "
        "AND returned_at IS NULL) OR "
        "(status = 'collected' AND collected_at IS NOT NULL AND due_at IS NOT NULL "
        "AND returned_at IS NULL) OR "
        "(status = 'returned' AND collected_at IS NOT NULL AND due_at IS NOT NULL "
        "AND returned_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_loans_duration",
        "loans",
        "collected_at IS NULL OR due_at = collected_at + interval '48 hours'",
    )
