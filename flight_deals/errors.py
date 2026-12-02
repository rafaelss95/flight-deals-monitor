"""Typed failures raised by the monitor."""

from __future__ import annotations


class FlightDealsError(Exception):
    """Base error for every failure this program raises on purpose."""

    def __init__(self, message: str) -> None:
        """Store the message and a stable ``name`` for logs."""
        super().__init__(message)
        self.name = type(self).__name__


class ConfigError(FlightDealsError):
    """Raised when settings or routes are invalid."""


class ScraperBlockedError(FlightDealsError):
    """Raised when a site refuses the browser."""

    def __init__(self, message: str, *, html_snapshot: str | None = None) -> None:
        """Store the message and the page that was refused, when one was captured."""
        super().__init__(message)
        self.html_snapshot = html_snapshot


class ScraperParseError(FlightDealsError):
    """Raised when a page shows a price that cannot be tied to a date."""

    def __init__(self, message: str, *, html_snapshot: str | None = None) -> None:
        """Store the message and the page that could not be parsed."""
        super().__init__(message)
        self.html_snapshot = html_snapshot


class NotifierError(FlightDealsError):
    """Raised when Telegram or GitHub rejects a message."""
