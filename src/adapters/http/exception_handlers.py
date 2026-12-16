"""Translate application exceptions into HTTP responses."""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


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
