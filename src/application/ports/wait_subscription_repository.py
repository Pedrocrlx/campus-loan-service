"""Define the outbound port for persisting email subscriptions."""

from typing import Protocol
from uuid import UUID

from src.domain.waitlist_subscription import WaitlistSubscription


class WaitlistSubscriptionRepository(Protocol):
    """Provide persistence operations required by subscription use cases."""

    async def subscribe(
        self, student_id: str, device_model_id: UUID
    ) -> WaitlistSubscription:
        """Persist a pending waitlist subscription for a device model.

        Args:
            student_id: Identifier of the student joining the waitlist.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted waitlist subscription.
        """
        ...
