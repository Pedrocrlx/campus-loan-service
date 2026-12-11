"""Represent subscriptions to device availability notifications."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.domain.timestamps import as_utc


class WaitlistStatus(Enum):
    """Describe whether an availability notification is pending or sent."""

    pending = "pending"
    notified = "notified"


@dataclass(frozen=True)
class WaitlistSubscription:
    """Record a student's request to be notified when a device model is available.

    Attributes:
        id: Unique identifier of the subscription.
        student_id: Identifier of the student who subscribed.
        device_model_id: Identifier of the device model the student is waiting for.
        status: Current notification status.
        created_at: Time when the student subscribed.
        notified_at: Time when the student was notified of availability.
    """

    id: UUID
    student_id: str
    device_model_id: UUID
    status: WaitlistStatus
    created_at: datetime
    notified_at: datetime | None = None

    def __post_init__(self) -> None:
        """Validate the student and notification details of the subscription.

        Raises:
            ValueError: If the student ID is blank, a pending subscription has
                a notification date, a notified subscription lacks one, or the
                notification date precedes the subscription date.
        """

        if not self.student_id.strip():
            raise ValueError("Student cannot be empty")

        if self.status == WaitlistStatus.notified:
            if self.notified_at is None:
                raise ValueError("Notified date must exist")

        if self.status == WaitlistStatus.pending:
            if self.notified_at is not None:
                raise ValueError(
                    "Notified date cannot be assigned if status is pending"
                )

        if self.notified_at is not None and as_utc(self.notified_at) < as_utc(
            self.created_at
        ):
            raise ValueError("Notified date cannot be before subscription")
