"""Structured log lines for the monitor."""

from __future__ import annotations

import logging
from typing import assert_never

from flight_deals.domain.enums import LogLevel

_LOGGER = logging.getLogger("flight_deals")


def configure_logging() -> None:
    """Send info and higher to standard error, once."""
    if _LOGGER.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)


def log_event(level: LogLevel, message: str, **details: object) -> None:
    """Write one log line at ``level``."""
    configure_logging()
    text = message if not details else f"{message} {details}"
    match level:
        case LogLevel.ERROR:
            _LOGGER.error("%s", text)
        case LogLevel.INFO:
            _LOGGER.info("%s", text)
        case LogLevel.WARN:
            _LOGGER.warning("%s", text)
        case _ as unreachable:
            assert_never(unreachable)
