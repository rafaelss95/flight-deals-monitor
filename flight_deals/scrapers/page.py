"""The slice of a browser page a scraper is allowed to touch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from flight_deals.scrapers.google_flights.cells import CalendarCell


@dataclass(frozen=True, slots=True)
class PageView:
    """Text captured from one navigation."""

    body_text: str
    calendar: tuple[CalendarCell, ...]
    html: str
    status: int | None
    title: str


class BrowserPage(Protocol):
    """Operations every scraper uses. Tests pass a fake."""

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        """Open ``url`` and return the visible text."""
