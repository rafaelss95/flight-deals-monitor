"""Read a flight card that shows a time, airports, and a price."""

from __future__ import annotations

import re

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.domain.dates import page_confirms_date
from flight_deals.domain.enums import Cabin, Currency, FareKind, Source
from flight_deals.domain.money import parse_displayed_amount, parse_displayed_miles
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.types import FareDraft, NormalizedFare
from flight_deals.scrapers.page_signals import page_shows_airports

_CARD = re.compile(
    r"(\d{1,2}:\d{2})\s*[–—-]\s*\d{1,2}:\d{2}(?:\+\d)?\s+"
    r"(.+?)\s+"
    r"(\d+h(?:\s*\d+\s*min)?|\d+\s*min)\s+"
    r"([A-Z]{3})\s*[–—-]\s*([A-Z]{3})\s+"
    r"(\d+\s+\S+|[A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+)?)\b"
    r"[\s\S]*?R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?",
    re.IGNORECASE,
)
_MILES_CARD = re.compile(
    r"(\d{1,2}:\d{2})\s*[–—-]\s*\d{1,2}:\d{2}(?:\+\d)?\s+"
    r"(.+?)\s+"
    r"(\d+h(?:\s*\d+\s*min)?|\d+\s*min)\s+"
    r"([A-Z]{3})\s*[–—-]\s*([A-Z]{3})\s+"
    r"(\d+\s+\S+|[A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+)?)\b"
    r"[\s\S]*?(\d{1,3}(?:\.\d{3})+|\d+)\s+(milhas|miles|pontos|points)\b",
    re.IGNORECASE,
)
_LEADING_CODE = re.compile(r"^([A-Z]{2,})(?=[A-Z][a-z])")
_COUNTED_STOPS = re.compile(r"(\d+)")
_COUNTED_STOPS_LINE = re.compile(r"\d+\s+\S+")
_AIRLINE_LIMIT = 80


def parse_itinerary_fares(
    *,
    country: Country,
    depart_date: str,
    destination: str,
    observed_at: str,
    origin: str,
    source: Source,
    text: str,
    url: str,
    fare_kind: FareKind = FareKind.CASH,
    return_date: str | None = None,
) -> list[NormalizedFare]:
    """Return fares whose card shows ``depart_date`` and both airports."""
    haystack = re.sub(r"[ \t]+", " ", text.replace("\u00a0", " "))
    if not page_confirms_date(haystack, depart_date, country):
        return []
    if not page_shows_airports(haystack, origin, destination):
        return []
    pattern = _MILES_CARD if fare_kind == FareKind.MILES else _CARD
    fares: list[NormalizedFare] = []
    for match in pattern.finditer(haystack):
        fare = _fare_from_match(
            country=country,
            depart_date=depart_date,
            destination=destination,
            match=match,
            observed_at=observed_at,
            origin=origin,
            fare_kind=fare_kind,
            return_date=return_date,
            source=source,
            url=url,
        )
        if fare is not None:
            fares.append(fare)
    return fares


def text_has_price(text: str, country: Country) -> bool:
    """Return whether any currency amount is visible."""
    return parse_displayed_amount(text.replace("\u00a0", " "), country) is not None


def _fare_from_match(
    *,
    country: Country,
    depart_date: str,
    destination: str,
    match: re.Match[str],
    fare_kind: FareKind,
    observed_at: str,
    origin: str,
    return_date: str | None,
    source: Source,
    url: str,
) -> NormalizedFare | None:
    airline_raw = match.group(2)
    shown_origin = match.group(4)
    shown_destination = match.group(5)
    stops_label = match.group(6)
    units = match.group(7)
    fraction = match.group(8)
    if airline_raw is None or stops_label is None or units is None:
        return None
    if shown_origin != origin or shown_destination != destination:
        return None
    if fare_kind == FareKind.MILES:
        unit = match.group(8)
        displayed = f"{units} {unit}"
        parsed_miles = parse_displayed_miles(displayed)
        if parsed_miles is None:
            return None
        currency = Currency.MILES
        amount = parsed_miles.cents
        shown = parsed_miles.displayed
    else:
        displayed = f"R$ {units},{fraction}" if fraction else f"R$ {units}"
        parsed_cash = parse_displayed_amount(displayed, country)
        if parsed_cash is None:
            return None
        currency = Currency(country_profile(country).currency.value)
        amount = parsed_cash.cents
        shown = parsed_cash.displayed
    return normalize_fare(
        FareDraft(
            airlines=(_clean_airline(airline_raw),),
            currency=currency,
            depart_date=depart_date,
            destination=shown_destination,
            displayed_price=shown,
            fare_kind=fare_kind,
            observed_at=observed_at,
            origin=shown_origin,
            price_cents=amount,
            return_date=return_date,
            source=source,
            stops=_stops(stops_label),
            url=url,
        ),
        cabin=Cabin.ECONOMY,
        country=country,
    )


def _clean_airline(raw: str) -> str:
    collapsed = " ".join(raw.split())
    match = _LEADING_CODE.match(collapsed)
    if match:
        return match.group(1)[:_AIRLINE_LIMIT]
    return collapsed[:_AIRLINE_LIMIT]


def _stops(label: str) -> int | None:
    if _COUNTED_STOPS_LINE.fullmatch(label.strip()):
        counted = _COUNTED_STOPS.match(label)
        if counted:
            return int(counted.group(1))
    if any(character.isdigit() for character in label):
        return None
    return 0
