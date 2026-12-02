"""Combine Google list cards and calendar cells."""

from __future__ import annotations

from typing import assert_never

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.domain.dates import page_confirms_date, parse_calendar_label_date
from flight_deals.domain.enums import Cabin, FareKind, Source
from flight_deals.domain.money import (
    parse_displayed_amount,
    parse_displayed_miles,
    parse_whole_amount,
)
from flight_deals.domain.normalize import cheapest_per_date, normalize_fare
from flight_deals.domain.types import FareDraft, NormalizedFare, SearchRequest
from flight_deals.scrapers.google_flights.cells import CalendarCell
from flight_deals.scrapers.google_flights.encode import google_flights_url
from flight_deals.scrapers.itinerary import parse_itinerary_fares
from flight_deals.scrapers.page_signals import page_shows_airports, page_shows_currency_brl


def collect_google_fares(
    *,
    body_text: str,
    cells: tuple[CalendarCell, ...],
    country: Country,
    observed_at: str,
    request: SearchRequest,
) -> list[NormalizedFare]:
    """Return dated prices that the page actually shows."""
    destination = request.destination
    if destination is None:
        return []
    if not _page_has_amount(body_text, request.fare_kind):
        return []
    if not page_shows_airports(body_text, request.origin, destination):
        return []
    listed = parse_itinerary_fares(
        country=country,
        depart_date=request.focus_date,
        destination=destination,
        observed_at=observed_at,
        origin=request.origin,
        source=Source.GOOGLE_FLIGHTS,
        text=body_text,
        fare_kind=request.fare_kind,
        return_date=_confirmed_return(body_text, request, country),
        url=google_flights_url(
            request.origin,
            destination,
            request.focus_date,
            request.adults,
            country,
            return_date=request.return_date,
        ),
    )
    calendar = (
        ()
        if request.fare_kind == FareKind.MILES
        else _calendar_fares(cells, country, observed_at, request)
    )
    combined = cheapest_per_date([*listed, *calendar])
    return [
        fare for fare in combined if request.window_start <= fare.depart_date <= request.window_end
    ]


def _calendar_fares(
    cells: tuple[CalendarCell, ...],
    country: Country,
    observed_at: str,
    request: SearchRequest,
) -> list[NormalizedFare]:
    destination = request.destination
    if destination is None:
        return []
    fares: list[NormalizedFare] = []
    for cell in cells:
        depart_date = parse_calendar_label_date(cell.aria_label, country)
        if depart_date is None:
            continue
        day_token = str(int(depart_date[8:10]))
        price_line = next(
            (
                line
                for line in cell.lines
                if line != day_token
                and (
                    parse_whole_amount(line, country) is not None
                    or parse_displayed_amount(line, country) is not None
                )
            ),
            None,
        )
        if price_line is None:
            continue
        parsed = parse_displayed_amount(price_line, country) or parse_whole_amount(
            price_line, country
        )
        if parsed is None:
            continue
        fare = normalize_fare(
            FareDraft(
                airlines=(),
                currency=country_profile(country).currency,
                depart_date=depart_date,
                destination=destination,
                displayed_price=parsed.displayed,
                fare_kind=FareKind.CASH,
                observed_at=observed_at,
                origin=request.origin,
                price_cents=parsed.cents,
                return_date=None,
                source=Source.GOOGLE_FLIGHTS,
                stops=None,
                url=google_flights_url(
                    request.origin,
                    destination,
                    depart_date,
                    request.adults,
                    country,
                    return_date=request.return_date,
                ),
            ),
            cabin=Cabin.ECONOMY,
            country=country,
        )
        if fare is not None:
            fares.append(fare)
    return fares


def _page_has_amount(text: str, fare_kind: FareKind) -> bool:
    match fare_kind:
        case FareKind.CASH:
            return page_shows_currency_brl(text)
        case FareKind.MILES:
            return parse_displayed_miles(text) is not None
        case _ as unreachable:
            assert_never(unreachable)


def _confirmed_return(text: str, request: SearchRequest, country: Country) -> str | None:
    if request.return_date is None:
        return None
    if page_confirms_date(text, request.return_date, country):
        return request.return_date
    return None
