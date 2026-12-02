"""Abstract scraper. One subclass per site."""

from __future__ import annotations

from abc import ABC, abstractmethod

from flight_deals.domain.enums import Source
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.scrapers.page import BrowserPage


class Scraper(ABC):
    """A site that can turn a :class:`SearchRequest` into a :class:`ScrapeResult`."""

    covers_anywhere: bool
    covers_flexible_dates: bool
    display_name: str
    source: Source

    @abstractmethod
    def search(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        """Open the site and return only prices the page shows."""

    def url(self, request: SearchRequest) -> str:
        """Return the search URL. Subclasses that have one override this."""
        _ = request
        return ""
