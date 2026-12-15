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
