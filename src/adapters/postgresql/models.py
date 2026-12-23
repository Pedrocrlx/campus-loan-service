"""Map the Loan Service tables to PostgreSQL using SQLAlchemy."""

from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from src.domain.loan import LoanStatus
from src.domain.waitlist_subscription import WaitlistStatus

ACTIVE_LOAN_STATUSES = (LoanStatus.reserved, LoanStatus.collected)
ACTIVE_LOAN_STATUS = sa.column("status", sa.Enum(LoanStatus)).in_(ACTIVE_LOAN_STATUSES)


class Base(DeclarativeBase):
    """Collect SQLAlchemy metadata for the Loan Service database."""


class StudentRow(Base):
    """Persist a student's Auth0 subject and email address.

    Attributes:
        id: Auth0 subject for the configured issuer.
        email: Verified contact address for loan and waitlist notifications.
    """

    __tablename__ = "students"

    id: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    email: Mapped[str] = mapped_column(sa.Text)


class DeviceUnitRow(Base):
    """Persist a physical inventory unit.

    Attributes:
        id: Identifier of the physical unit.
        device_model_id: Identifier of the model owned by Catalog Service.
    """

    __tablename__ = "device_units"
    __table_args__ = (
        sa.UniqueConstraint("id", "device_model_id", name="uq_device_units_id_model"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    device_model_id: Mapped[UUID] = mapped_column(index=True)


class LoanRow(Base):
    """Persist a reservation and its collection and return timestamps.

    Attributes:
        id: Identifier of the loan.
        student_id: Identifier of the student borrowing the unit.
        device_unit_id: Identifier of the assigned physical unit.
        device_model_id: Catalog model of the assigned physical unit.
        status: Current stage of the loan.
        reserved_at: Time when the reservation was created.
        collected_at: Time when staff recorded collection, if collected.
        due_at: Return deadline, set at reservation.
        returned_at: Time when staff recorded the return, if returned.
    """

    __tablename__ = "loans"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["device_unit_id", "device_model_id"],
            ["device_units.id", "device_units.device_model_id"],
            name="fk_loans_unit_model",
        ),
        sa.Index(
            "uq_active_loan_student_model",
            "student_id",
            "device_model_id",
            unique=True,
            postgresql_where=ACTIVE_LOAN_STATUS,
        ),
        sa.CheckConstraint(
            "(status = 'reserved' AND collected_at IS NULL "
            "AND returned_at IS NULL) OR "
            "(status = 'collected' AND collected_at IS NOT NULL "
            "AND returned_at IS NULL) OR "
            "(status = 'returned' AND collected_at IS NOT NULL "
            "AND returned_at IS NOT NULL)",
            name="ck_loans_status_timestamps",
        ),
        sa.CheckConstraint(
            "collected_at IS NULL OR collected_at >= reserved_at",
            name="ck_loans_collection_chronology",
        ),
        sa.CheckConstraint(
            "returned_at IS NULL OR returned_at >= collected_at",
            name="ck_loans_return_chronology",
        ),
        sa.CheckConstraint(
            "due_at = reserved_at + interval '48 hours'",
            name="ck_loans_duration",
        ),
        sa.Index(
            "uq_loans_active_unit",
            "device_unit_id",
            unique=True,
            postgresql_where=ACTIVE_LOAN_STATUS,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[str] = mapped_column(sa.ForeignKey("students.id"))
    device_unit_id: Mapped[UUID]
    device_model_id: Mapped[UUID]
    status: Mapped[LoanStatus] = mapped_column(sa.Enum(LoanStatus, name="loan_status"))
    reserved_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    collected_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    due_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    returned_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))


class WaitlistSubscriptionRow(Base):
    """Persist the subscription of a student to model availability.

    Attributes:
        id: Identifier of the subscription.
        student_id: Identifier of the subscribed student.
        device_model_id: Identifier of the model owned by Catalog Service.
        status: Current notification status.
        created_at: Time when the subscription was created.
        notified_at: Time when the student was notified, if notified.
    """

    __tablename__ = "waitlist_subscriptions"
    __table_args__ = (
        sa.Index(
            "uq_waitlist_pending_student_model",
            "student_id",
            "device_model_id",
            unique=True,
            postgresql_where=sa.text("status = 'pending'"),
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND notified_at IS NULL) OR "
            "(status = 'notified' AND notified_at IS NOT NULL "
            "AND notified_at >= created_at)",
            name="ck_waitlist_subscriptions_notification",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[str] = mapped_column(sa.ForeignKey("students.id"))
    device_model_id: Mapped[UUID]
    status: Mapped[WaitlistStatus] = mapped_column(
        sa.Enum(WaitlistStatus, name="waitlist_status")
    )
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
