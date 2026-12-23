"""Expose loan and inventory operations over HTTP."""

from fastapi import APIRouter, Request
from src.adapters.http.schemas import (
    CreateReservationRequest,
    DeviceModelAvailabilityResponse,
    DeviceUnitAvailabilityResponse,
    HealthResponse,
    LoanResponse,
    WaitlistResponse,
)
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.loan_repository import PostgreSQLLoanRepository
from src.adapters.postgresql.waitlist_repository import PostgreSQLWaitlistRepository
from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitAvailability,
)
from src.application.use_cases.count_device_model_avaiability import CountDeviceModel
from src.application.use_cases.list_device_unit_availability import (
    ListDeviceUnitAvailability,
)
from src.application.use_cases.reserve_device import ReserveDevice
from src.application.use_cases.subscribe_to_waitlist import SubscribeToWaitlist
from src.domain.loan import Loan
from src.domain.waitlist_subscription import WaitlistSubscription

router = APIRouter()


@router.get("/health", response_model=HealthResponse, status_code=200)
async def health_check() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@router.get(
    "/device-unit/availability",
    response_model=list[DeviceUnitAvailabilityResponse],
    status_code=200,
)
async def list_device_unit_availability(
    request: Request,
) -> list[DeviceUnitAvailability]:
    """List physical device units and their current availability.

    Args:
        request: Request providing access to the application session factory.

    Returns:
        One availability record per physical unit.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLDeviceUnitRepository(session)
        use_case = ListDeviceUnitAvailability(repository)
        return await use_case.execute()


@router.get(
    "/device-model/availability",
    response_model=list[DeviceModelAvailabilityResponse],
    status_code=200,
)
async def list_device_model_availability(
    request: Request,
) -> list[DeviceModelAvailability]:
    """Count available physical units for each device model.

    Args:
        request: Request providing access to the application session factory.

    Returns:
        One count per inventory model, including models with no available units.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLDeviceUnitRepository(session)
        use_case = CountDeviceModel(repository)
        return await use_case.execute()


@router.post("/loan", response_model=LoanResponse, status_code=201)
async def create_reservation(request: Request, body: CreateReservationRequest) -> Loan:
    """Reserve an available unit of the requested model for an existing student.

    Args:
        request: Request providing access to the application session factory.
        body: Student identifier and requested device model identifier.

    Returns:
        The saved loan with the assigned unit and a deadline 48 hours after
        reservation.

    Raises:
        ActiveStudentModelLoanError: If the student already has an active loan
            for the requested model.
        DeviceUnavailableError: If no unit can be reserved for the requested model.
        InvalidLoanError: If the student identifier is blank.
        UnknownStudentError: If the student does not exist.
        ReservationUnavailableError: If the reservation cannot be completed safely.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLLoanRepository(session)
        use_case = ReserveDevice(repository)
        return await use_case.execute(
            student_id=body.student_id,
            device_model_id=body.device_model_id,
        )


@router.post("/waitlist", response_model=WaitlistResponse, status_code=201)
async def create_waitlist_subscription(
    request: Request, body: CreateReservationRequest
) -> WaitlistSubscription:
    """Subscribe a student to notifications when a unit becomes available.

    Args:
        request: Request providing access to the application session factory.
        body: Student identifier and requested device model identifier.

    Returns:
        The saved pending waitlist subscription.

    Raises:
        DeviceModelNotFoundError: If the model is absent from inventory.
        DeviceModelAvailableError: If the model has available units.
        PendingWaitlistSubscriptionError: If the student already has a pending
            subscription for the model.
        UnknownStudentError: If the student does not exist.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLWaitlistRepository(session)
        use_case = SubscribeToWaitlist(repository)
        return await use_case.execute(
            student_id=body.student_id,
            device_model_id=body.device_model_id,
        )
