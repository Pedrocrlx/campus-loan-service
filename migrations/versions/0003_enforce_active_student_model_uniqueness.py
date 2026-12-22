"""Enforce one active loan per student and device model."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Backfill model IDs and reject existing duplicate active loans."""
    op.add_column("loans", sa.Column("device_model_id", sa.Uuid(), nullable=True))
    op.execute(
        "UPDATE loans SET device_model_id = device_units.device_model_id "
        "FROM device_units WHERE loans.device_unit_id = device_units.id"
    )
    op.alter_column("loans", "device_model_id", existing_type=sa.Uuid(), nullable=False)
    op.create_unique_constraint(
        "uq_device_units_id_model", "device_units", ["id", "device_model_id"]
    )
    op.drop_constraint("loans_device_unit_id_fkey", "loans", type_="foreignkey")
    op.create_foreign_key(
        "fk_loans_unit_model",
        "loans",
        "device_units",
        ["device_unit_id", "device_model_id"],
        ["id", "device_model_id"],
    )
    op.create_index(
        "uq_active_loan_student_model",
        "loans",
        ["student_id", "device_model_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('reserved', 'collected')"),
    )


def downgrade() -> None:
    """Restore the unit foreign key and remove the model uniqueness rule."""
    op.drop_index("uq_active_loan_student_model", table_name="loans")
    op.drop_constraint("fk_loans_unit_model", "loans", type_="foreignkey")
    op.create_foreign_key(
        "loans_device_unit_id_fkey", "loans", "device_units", ["device_unit_id"], ["id"]
    )
    op.drop_constraint("uq_device_units_id_model", "device_units", type_="unique")
    op.drop_column("loans", "device_model_id")
