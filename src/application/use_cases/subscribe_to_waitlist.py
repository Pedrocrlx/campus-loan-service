"""Subscribe user to waitlist using the supplied repository port."""

from uuid import UUID

from src.application.ports.wait_subscription_repository import (
    WaitlistSubscriptionRepository,
)
from src.domain.waitlist_subscription import WaitlistSubscription


class SubscribeToWaitlist:
    """Subscribe user to waitlist."""

    def __init__(self, repository: WaitlistSubscriptionRepository) -> None:
        """Initialize the use case with a waitlist subscription repository.

        Args:
            repository: The repository used to subscribe users emails to waitlist.
        """
        self.repository: WaitlistSubscriptionRepository = repository

    async def execute(
        self, student_id: str, device_model_id: UUID
    ) -> WaitlistSubscription:
        """Subscribe a student to availability notifications for a device model.

        Args:
            student_id: Identifier of the student joining the waitlist.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted pending waitlist subscription.
        """
        return await self.repository.subscribe(student_id, device_model_id)
