"""Subscribe user to waitlist using the supplied repository port."""

import logging
from uuid import UUID

from src.application.ports.wait_subscription_repository import (
    WaitlistSubscriptionRepository,
)
from src.domain.waitlist_subscription import WaitlistSubscription
from src.errors import (
    DeviceModelAvailableError,
    DeviceModelNotFoundError,
    PendingWaitlistSubscriptionError,
)

logger = logging.getLogger(__name__)


class SubscribeToWaitlist:
    """Subscribe user to waitlist."""

    def __init__(
        self,
        repository: WaitlistSubscriptionRepository,
    ) -> None:
        """Initialize the use case with a waitlist repository.

        Args:
            repository: Repository providing subscription operations and transactions.
        """
        self.repository = repository

    async def execute(
        self, student_id: str, device_model_id: UUID
    ) -> WaitlistSubscription:
        """Subscribe a student to availability notifications for a device model.

        Args:
            student_id: Identifier of the student joining the waitlist.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted pending waitlist subscription.

        Raises:
            DeviceModelNotFoundError: If the model is absent from inventory.
            DeviceModelAvailableError: If the model has available units.
            PendingWaitlistSubscriptionError: If the student already has a pending
                subscription for the model.
            UnknownStudentError: If the student does not exist.
        """
        logger.debug(
            "Attempting waitlist subscription | device_model_id=%s", device_model_id
        )
        async with self.repository.transaction(device_model_id) as device_repository:
            # Check whether the model exists in the current inventory.
            availability = await device_repository.list_availability_by_model()
            model = next(
                (
                    item
                    for item in availability
                    if item.device_model_id == device_model_id
                ),
                None,
            )
            if model is None:
                raise DeviceModelNotFoundError

            # Check whether any units of the model are available.
            if model.available_count > 0:
                raise DeviceModelAvailableError

            # Check whether the student already has a pending subscription for this model.
            if await self.repository.has_pending_subscription(
                student_id, device_model_id
            ):
                raise PendingWaitlistSubscriptionError

            subscription = await self.repository.subscribe(student_id, device_model_id)

        logger.info(
            "Waitlist subscription created | subscription_id=%s | device_model_id=%s",
            subscription.id,
            device_model_id,
        )
        return subscription
