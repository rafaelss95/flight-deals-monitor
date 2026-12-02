"""Google Flights route calendar and explore search."""

from __future__ import annotations

from flight_deals.configuration.countries import Country
from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import PageSignal, ScrapeStatus, Source
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.domain.wording import counted
from flight_deals.errors import ScraperBlockedError, ScraperParseError
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.google_flights.encode import google_flights_url
from flight_deals.scrapers.google_flights.explore import fares_from_explore_text, google_explore_url
from flight_deals.scrapers.google_flights.parse import collect_google_fares
from flight_deals.scrapers.itinerary import text_has_price
from flight_deals.scrapers.page import BrowserPage, PageView
from flight_deals.scrapers.page_signals import classify_page, clip_html, page_shows_currency_brl


class GoogleFlightsScraper(Scraper):
    """Google Flights, including the explore page for anywhere."""

    covers_anywhere = True
    covers_flexible_dates = True
    display_name = "Google Flights"
    source = Source.GOOGLE_FLIGHTS

    def __init__(self, country: Country) -> None:
        """Store the country used to read month names and prices."""
        self._country = country

    def search(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        """Search one route, or explore every destination when none was asked."""
        if request.destination is None:
            return self._anywhere(request, page)
        return self._route(request, page)

    def _anywhere(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        url = google_explore_url(request.origin, self._country)
        view = page.capture(url, open_calendar=False)
        try:
            return self._explore_view(request, view, url)
        except ScraperBlockedError as error:
            return _failure(str(error), ScrapeStatus.BLOCKED, error.html_snapshot)
        except ScraperParseError as error:
            return _failure(str(error), ScrapeStatus.MALFORMED, error.html_snapshot)

    def _route(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        destination = request.destination
        if destination is None:
            return _failure("Missing destination.", ScrapeStatus.ERROR, None)
        url = google_flights_url(
            request.origin,
            destination,
            request.focus_date,
            request.adults,
            self._country,
            return_date=request.return_date,
        )
        view = page.capture(url, open_calendar=True)
        try:
            return self._route_view(request, view)
        except ScraperBlockedError as error:
            return _failure(str(error), ScrapeStatus.BLOCKED, error.html_snapshot)
        except ScraperParseError as error:
            return _failure(str(error), ScrapeStatus.MALFORMED, error.html_snapshot)

    def _explore_view(self, request: SearchRequest, view: PageView, url: str) -> ScrapeResult:
        signal = classify_page(http_status=view.status, text=view.body_text, title=view.title)
        if signal == PageSignal.BLOCKED:
            message = "Google Flights asked for verification or refused access."
            raise ScraperBlockedError(message, html_snapshot=clip_html(view.html))
        fares = fares_from_explore_text(
            country=self._country,
            observed_at=as_utc_text(request.observed_at),
            origin=request.origin,
            text=view.body_text,
            url=url,
        )
        if fares:
            detail = f"{counted(len(fares), 'destination', 'destinations')} with a visible price."
            return ScrapeResult(
                detail=detail, fares=tuple(fares), html_snapshot=None, status=ScrapeStatus.OK
            )
        if text_has_price(view.body_text, self._country):
            message = "Explore showed prices that could not be tied to a place and dates."
            raise ScraperParseError(message, html_snapshot=clip_html(view.html))
        return _failure(
            "Explore opened without destination prices.", ScrapeStatus.EMPTY, clip_html(view.html)
        )

    def _route_view(self, request: SearchRequest, view: PageView) -> ScrapeResult:
        signal = classify_page(http_status=view.status, text=view.body_text, title=view.title)
        if signal == PageSignal.BLOCKED:
            message = "Google Flights asked for verification or refused access."
            raise ScraperBlockedError(message, html_snapshot=clip_html(view.html))
        fares = collect_google_fares(
            body_text=view.body_text,
            cells=view.calendar,
            country=self._country,
            observed_at=as_utc_text(request.observed_at),
            request=request,
        )
        if fares:
            detail = f"{counted(len(fares), 'date', 'dates')} with a visible price."
            return ScrapeResult(
                detail=detail, fares=tuple(fares), html_snapshot=None, status=ScrapeStatus.OK
            )
        if signal == PageSignal.NO_AVAILABILITY:
            return _failure(
                "Google Flights said there are no flights.", ScrapeStatus.NO_AVAILABILITY, None
            )
        if text_has_price(view.body_text, self._country) or page_shows_currency_brl(view.body_text):
            message = "The page has price text, but no date was tied to an amount."
            raise ScraperParseError(message, html_snapshot=clip_html(view.html))
        return _failure(
            "The page opened with no price and no no-availability notice.",
            ScrapeStatus.EMPTY,
            clip_html(view.html),
        )


def _failure(detail: str, status: ScrapeStatus, html_snapshot: str | None) -> ScrapeResult:
    return ScrapeResult(detail=detail, fares=(), html_snapshot=html_snapshot, status=status)
