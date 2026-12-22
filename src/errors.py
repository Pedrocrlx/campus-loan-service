"""Define exceptions for violations of loan domain rules."""


class InvalidLoanError(ValueError):
    """Indicate that a loan violates a domain invariant.

    Attributes:
        message: Description of the violated invariant.
    """

    def __init__(self, message: str) -> None:
        """Initialize the exception with the details of the violation.

        Args:
            message: Description of the violated invariant.
        """

        self.message = message
        super().__init__(self.message)


class DeviceUnavailableError(Exception):
    """Indicate that no device unit is available for reservation."""


class ActiveStudentModelLoanError(Exception):
    """Indicate that the student already has an active loan for the model."""


class UnknownStudentError(Exception):
    """Indicate that the student does not exist."""


class ReservationUnavailableError(Exception):
    """Indicate that a reservation cannot be safely completed right now."""
