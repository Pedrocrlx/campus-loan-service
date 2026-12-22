"""Translate application exceptions into HTTP responses."""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


async def active_student_model_loan_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Return a conflict when the student already has an active model loan.

    Args:
        request: Incoming HTTP request.
        exc: Application exception raised during the request.

    Returns:
        HTTP 409 response describing the conflict.
    """
    logger.info("%s %s - active student model loan", request.method, request.url.path)
    return JSONResponse(
        status_code=409,
        content={"message": "Student already has an active loan for this model."},
    )


async def device_unavailable_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Log the unavailable model and return HTTP 409."""
    logger.info("%s %s - %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=409,
        content={"message": "No units available for this device model."},
    )


async def unknown_student_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return a safe response when the requested student does not exist.

    Args:
        request: Incoming HTTP request.
        exc: Application exception raised during the request.

    Returns:
        HTTP 422 response describing the invalid student.
    """
    logger.info("%s %s - unknown student", request.method, request.url.path)
    return JSONResponse(status_code=422, content={"message": "Student does not exist."})


async def reservation_unavailable_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Return a safe response when reservation is temporarily unavailable.

    Args:
        request: Incoming HTTP request.
        exc: Application exception raised during the request.

    Returns:
        HTTP 503 response describing the temporary failure.
    """
    logger.warning(
        "%s %s - reservation temporarily unavailable", request.method, request.url.path
    )
    return JSONResponse(
        status_code=503,
        content={
            "message": "Reservation could not be confirmed. Check your reservations before retrying."
        },
    )
