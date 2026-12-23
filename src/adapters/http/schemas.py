"""Define HTTP request and response schemas for the Loan Service."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from src.domain.loan import LoanStatus
from src.domain.waitlist_subscription import WaitlistStatus


class HealthResponse(BaseModel):
    """Report the service health."""

    status: Literal["ok"]


class DeviceUnitAvailabilityResponse(BaseModel):
    """Report whether a physical device unit is available."""

    model_config = ConfigDict(from_attributes=True)

    device_unit_id: UUID
    device_model_id: UUID
    available: bool


class DeviceModelAvailabilityResponse(BaseModel):
    """Report the available unit count for a catalog model."""

    model_config = ConfigDict(from_attributes=True)

    device_model_id: UUID
    available_count: int


class CreateReservationRequest(BaseModel):
    """Identify the student and device model for a reservation.

    Attributes:
        student_id: Identifier of an existing student.
        device_model_id: Catalog identifier of the requested device model.
    """

    student_id: str
    device_model_id: UUID


class LoanResponse(BaseModel):
    """Describe the assigned unit, student and loan lifecycle timestamps."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: str
    device_unit_id: UUID
    status: LoanStatus
    reserved_at: datetime
    due_at: datetime
    collected_at: datetime | None
    returned_at: datetime | None


class WaitlistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: str
    device_model_id: UUID
    status: WaitlistStatus
    created_at: datetime
    notified_at: datetime | None = None
