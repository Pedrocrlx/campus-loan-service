"""Enforce one pending waitlist subscription per student and model."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the unique index for pending waitlist subscriptions."""
    op.create_index(
        "uq_waitlist_pending_student_model",
        "waitlist_subscriptions",
        ["student_id", "device_model_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    """Drop the unique index for pending waitlist subscriptions."""
    op.drop_index(
        "uq_waitlist_pending_student_model", table_name="waitlist_subscriptions"
    )
