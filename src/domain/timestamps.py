"""Normalize timestamps for comparisons in the loan domain."""

from datetime import UTC, datetime


def as_utc(timestamp: datetime) -> datetime:
    """Convert a time to UTC if it has a time zone.

    Args:
        timestamp: Time to convert.

    Returns:
        The same instant in UTC, or the original time if it has no time zone.

    Example:
        >>> local_time = datetime.fromisoformat("2026-07-01T10:00:00+01:00")
        >>> as_utc(local_time).isoformat()
        '2026-07-01T09:00:00+00:00'
    """
    if timestamp.utcoffset() is None:
        return timestamp
    return timestamp.astimezone(UTC)
