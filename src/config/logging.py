"""Configure application logging."""

import os
from logging.config import dictConfig


def configure_logging() -> None:
    """Send application logs to stdout at the configured level."""
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "detailed": {
                    "format": "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "detailed",
                    "stream": "ext://sys.stdout",
                }
            },
            "root": {
                "level": os.getenv("LOGGING_HANDLER_LEVEL", "INFO").upper(),
                "handlers": ["console"],
            },
        }
    )
