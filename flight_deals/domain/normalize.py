"""Accept a fare only when the cents match text taken from the page."""

from __future__ import annotations

import re
from typing import assert_never

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.domain.dates import is_iso_date
from flight_deals.domain.enums import Cabin, Currency, FareKind
from flight_deals.domain.money import (
    ParsedAmount,
    parse_displayed_amount,
    parse_displayed_miles,
    parse_whole_amount,
)
from flight_deals.domain.types import FareDraft, NormalizedFare

_IATA = re.compile(r"^[A-Z]{3}$")
_PLACE = re.compile(r"^[\w][\w\s.'’,.-]{0,60}$", re.UNICODE)
_MAXIMUM_STOPS = 6
_DETAIL_WEIGHT = 1


def normalize_fare(draft: FareDraft, *, cabin: Cabin, country: Country) -> NormalizedFare | None:
    """Return a fare when every field is present and the price text matches."""
    if not _acceptable(draft, country):
        return None
    parsed = _parsed_amount(draft, country)
    if parsed is None or parsed.cents != draft.price_cents:
        return None
    airlines = tuple(airline.strip() for airline in draft.airlines if airline.strip())
    return NormalizedFare(
        airlines=airlines,
        cabin=cabin,
        currency=draft.currency,
        depart_date=draft.depart_date,
        destination=draft.destination,
        displayed_price=parsed.displayed,
        fare_kind=draft.fare_kind,
        observed_at=draft.observed_at,
        origin=draft.origin,
        price_cents=draft.price_cents,
        return_date=draft.return_date,
        source=draft.source,
        stops=draft.stops,
        url=draft.url,
    )


def cheapest_per_date(
    fares: tuple[NormalizedFare, ...] | list[NormalizedFare],
) -> list[NormalizedFare]:
    """Keep the best fare for each departure date."""
    by_date: dict[str, NormalizedFare] = {}
    for fare in fares:
        current = by_date.get(fare.depart_date)
        if current is None or _prefer(fare, current):
            by_date[fare.depart_date] = fare
    return sorted(by_date.values(), key=lambda fare: fare.depart_date)


def split_absurd(
    fares: list[NormalizedFare],
    minimum_cents: int,
    maximum_cents: int,
) -> tuple[list[NormalizedFare], int]:
    """Drop prices outside the accepted range and count how many were dropped."""
    sane: list[NormalizedFare] = []
    absurd_count = 0
    for fare in fares:
        if fare.price_cents < minimum_cents or fare.price_cents > maximum_cents:
            absurd_count += 1
        else:
            sane.append(fare)
    return sane, absurd_count


def _acceptable(draft: FareDraft, country: Country) -> bool:
    destination_ok = bool(_IATA.fullmatch(draft.destination) or _PLACE.fullmatch(draft.destination))
    return_ok = draft.return_date is None or is_iso_date(draft.return_date)
    return bool(
        _IATA.fullmatch(draft.origin)
        and destination_ok
        and draft.origin != draft.destination
        and is_iso_date(draft.depart_date)
        and return_ok
        and _currency_matches(draft, country)
        and draft.url
        and draft.displayed_price
        and draft.observed_at
        and draft.price_cents > 0
        and _stops_ok(draft.stops),
    )


def _parsed_amount(draft: FareDraft, country: Country) -> ParsedAmount | None:
    match draft.fare_kind:
        case FareKind.CASH:
            return parse_displayed_amount(draft.displayed_price, country) or parse_whole_amount(
                draft.displayed_price,
                country,
            )
        case FareKind.MILES:
            return parse_displayed_miles(draft.displayed_price)
        case _ as unreachable:
            assert_never(unreachable)


def _currency_matches(draft: FareDraft, country: Country) -> bool:
    match draft.fare_kind:
        case FareKind.CASH:
            return draft.currency == country_profile(country).currency
        case FareKind.MILES:
            return draft.currency == Currency.MILES
        case _ as unreachable:
            assert_never(unreachable)


def _stops_ok(stops: int | None) -> bool:
    if stops is None:
        return True
    return 0 <= stops <= _MAXIMUM_STOPS


def _prefer(candidate: NormalizedFare, current: NormalizedFare) -> bool:
    if candidate.price_cents != current.price_cents:
        return candidate.price_cents < current.price_cents
    return _detail(candidate) > _detail(current)


def _detail(fare: NormalizedFare) -> int:
    airline_score = _DETAIL_WEIGHT if fare.airlines else 0
    stop_score = _DETAIL_WEIGHT if fare.stops is not None else 0
    return airline_score + stop_score
