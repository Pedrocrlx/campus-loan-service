"""Define the request body for loan reservations."""

from uuid import UUID

from pydantic import BaseModel


class CreateReservationRequest(BaseModel):
    """Identify the student and device model for a reservation.

    Attributes:
        student_id: Identifier of an existing student.
        device_model_id: Catalog identifier of the requested device model.
    """

    student_id: str
    device_model_id: UUID
