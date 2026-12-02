"""Shared one-date search used by the airline sites and Skyscanner."""

from __future__ import annotations

from flight_deals.configuration.countries import Country
from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import PageSignal, ScrapeStatus
from flight_deals.domain.types import NormalizedFare, ScrapeResult, SearchRequest
from flight_deals.errors import ScraperBlockedError, ScraperParseError
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.itinerary import parse_itinerary_fares, text_has_price
from flight_deals.scrapers.page import BrowserPage, PageView
from flight_deals.scrapers.page_signals import classify_page, clip_html


class SiteScraper(Scraper):
    """Opens one URL and reads flight cards for a single date."""

    covers_flexible_dates = False

    def __init__(self, country: Country) -> None:
        """Store the country whose currency the cards use."""
        self._country = country

    def search(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        """Open the search URL and return the fares the page shows."""
        if request.destination is None and not self.covers_anywhere:
            return _result(
                f"{self.display_name} does not search every destination.",
                ScrapeStatus.ERROR,
                None,
            )
        view = page.capture(self.url(request), open_calendar=False)
        try:
            return self._from_view(request, view)
        except ScraperBlockedError as error:
            return _result(str(error), ScrapeStatus.BLOCKED, error.html_snapshot)
        except ScraperParseError as error:
            return _result(str(error), ScrapeStatus.MALFORMED, error.html_snapshot)

    def _from_view(self, request: SearchRequest, view: PageView) -> ScrapeResult:
        if not isinstance(view, PageView):
            message = "page capture was not a PageView"
            raise ScraperParseError(message)
        signal = classify_page(http_status=view.status, text=view.body_text, title=view.title)
        snapshot = clip_html(view.html)
        if signal == PageSignal.BLOCKED:
            snippet = " ".join(view.body_text.split())[:180]
            message = f"HTTP {view.status} on {view.title or self.display_name}. {snippet}"
            raise ScraperBlockedError(message, html_snapshot=snapshot)
        destination = request.destination
        fares = (
            []
            if destination is None
            else parse_itinerary_fares(
                country=self._country,
                depart_date=request.focus_date,
                destination=destination,
                observed_at=as_utc_text(request.observed_at),
                origin=request.origin,
                source=self.source,
                text=view.body_text,
                url=self.url(request),
            )
        )
        if fares:
            return _result(
                f"{len(fares)} visible fares for {request.focus_date}.",
                ScrapeStatus.OK,
                None,
                tuple(fares),
            )
        if signal == PageSignal.NO_AVAILABILITY:
            return _result(
                "The page said there is no flight on that date.", ScrapeStatus.NO_AVAILABILITY, None
            )
        if text_has_price(view.body_text, self._country):
            message = "The page showed a price, but it was not on a card with a confirmed date."
            raise ScraperParseError(message, html_snapshot=snapshot)
        detail = (
            "The everywhere page did not show a fare tied to a destination."
            if destination is None
            else "The page did not show a fare for the requested date."
        )
        return _result(detail, ScrapeStatus.EMPTY, snapshot)


def _result(
    detail: str,
    status: ScrapeStatus,
    html_snapshot: str | None,
    fares: tuple[NormalizedFare, ...] = (),
) -> ScrapeResult:
    return ScrapeResult(detail=detail, fares=fares, html_snapshot=html_snapshot, status=status)
