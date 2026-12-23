"""Define the outbound port for persisting email subscriptions."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from src.application.ports.device_unit_repository import DeviceUnitRepository
from src.domain.waitlist_subscription import WaitlistSubscription


class WaitlistSubscriptionRepository(Protocol):
    """Provide persistence operations required by subscription use cases."""

    def transaction(
        self, device_model_id: UUID
    ) -> AbstractAsyncContextManager[DeviceUnitRepository]:
        """Run subscription operations atomically with an inventory repository.

        Args:
            device_model_id: Identifier of the Catalog device model.

        Returns:
            A context manager yielding inventory access within the transaction.
        """
        ...

    async def has_pending_subscription(
        self, student_id: str, device_model_id: UUID
    ) -> bool:
        """Check whether a student has a pending subscription for a model.

        Args:
            student_id: Identifier of the student.
            device_model_id: Identifier of the Catalog device model.

        Returns:
            True if a pending subscription exists, otherwise False.
        """
        ...

    async def subscribe(
        self, student_id: str, device_model_id: UUID
    ) -> WaitlistSubscription:
        """Persist a pending waitlist subscription for a device model.

        Args:
            student_id: Identifier of the student joining the waitlist.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted waitlist subscription.

        Raises:
            PendingWaitlistSubscriptionError: If a pending subscription already exists.
            UnknownStudentError: If the student does not exist.
        """
        ...
