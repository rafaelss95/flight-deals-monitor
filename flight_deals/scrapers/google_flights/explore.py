"""Read Google Flights explore cards. Destinations stay the place name on the page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlencode

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.domain.dates import month_number
from flight_deals.domain.enums import Cabin, Currency, FareKind, Source
from flight_deals.domain.money import parse_displayed_amount
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.types import FareDraft, NormalizedFare

_SAME_MONTH = re.compile(
    r"(\d{1,2})\s*[–-]\s*(\d{1,2})\s+\S+\s+([^\s.]+)\.?\s+\S+\s+(\d{4})",
    re.IGNORECASE,
)
_CROSS_MONTH = re.compile(
    r"(\d{1,2})\s+\S+\s+([^\s.]+)\.?\s*[–-]\s*(\d{1,2})\s+\S+\s+([^\s.]+)\.?\s+\S+\s+(\d{4})",
    re.IGNORECASE,
)
_STOPS_WITH_COUNT = re.compile(r"^(\d+)\s+\S+$")
_PRICE_LINE = re.compile(r"^R\$")
_MAX_PLACE_LENGTH = 40
_SHORT_TOKEN = 3
_MAX_PLACE_WORDS = 4


@dataclass(frozen=True, slots=True)
class ExploreCard:
    """One explore result as printed."""

    depart_date: str
    displayed_price: str
    place: str
    price_cents: int
    return_date: str
    stops: int | None


def google_explore_url(origin: str, country: Country) -> str:
    """Return the explore URL for flights from ``origin`` in ``country``."""
    profile = country_profile(country)
    query = urlencode(
        {
            "curr": profile.currency.value,
            "gl": profile.country.value.lower(),
            "hl": profile.language_tag,
            "q": f"Flights from {origin}",
        },
    )
    return f"https://www.google.com/travel/explore?{query}"


def fares_from_explore_text(
    *,
    country: Country,
    observed_at: str,
    origin: str,
    text: str,
    url: str,
) -> list[NormalizedFare]:
    """Turn explore cards into fares. Unknown cards are skipped."""
    if origin.upper() not in text.upper():
        return []
    fares: list[NormalizedFare] = []
    for card in parse_explore_cards(text, country):
        fare = normalize_fare(
            FareDraft(
                airlines=(),
                currency=Currency.BRL,
                depart_date=card.depart_date,
                destination=card.place,
                displayed_price=card.displayed_price,
                fare_kind=FareKind.CASH,
                observed_at=observed_at,
                origin=origin,
                price_cents=card.price_cents,
                return_date=card.return_date,
                source=Source.GOOGLE_FLIGHTS,
                stops=card.stops,
                url=url,
            ),
            cabin=Cabin.ECONOMY,
            country=country,
        )
        if fare is not None:
            fares.append(fare)
    return fares


def parse_explore_cards(text: str, country: Country) -> list[ExploreCard]:
    """Read place, dates, stops, and price lines from explore text."""
    lines = [
        line.strip() for line in text.replace("\u00a0", " ").replace("\u2009", " ").splitlines()
    ]
    lines = [line for line in lines if line]
    cards: list[ExploreCard] = []
    for index, line in enumerate(lines):
        price = parse_displayed_amount(line, country)
        if price is None or _PRICE_LINE.match(line) is None:
            continue
        window = lines[max(0, index - 6) : index]
        date_line = next((item for item in reversed(window) if _date_range(item, country)), None)
        if date_line is None:
            continue
        dates = _date_range(date_line, country)
        if dates is None:
            continue
        place = _place_before(window, date_line)
        if place is None:
            continue
        cards.append(
            ExploreCard(
                depart_date=dates[0],
                displayed_price=price.displayed,
                place=place,
                price_cents=price.cents,
                return_date=dates[1],
                stops=_stops_after(window, date_line),
            ),
        )
    return cards


def _place_before(window: list[str], date_line: str) -> str | None:
    if date_line not in window:
        return None
    index = window.index(date_line)
    if index == 0:
        return None
    place = window[index - 1]
    if not _is_place(place):
        return None
    return place


def _is_place(line: str) -> bool:
    if len(line) > _MAX_PLACE_LENGTH or any(character.isdigit() for character in line):
        return False
    if _PRICE_LINE.search(line):
        return False
    words = line.split()
    if not words or len(words) > _MAX_PLACE_WORDS:
        return False
    return len(words[0]) >= _SHORT_TOKEN


def _stops_after(window: list[str], date_line: str) -> int | None:
    if date_line not in window:
        return None
    return _stops_in(window[window.index(date_line) + 1 :])


def _stops_in(window: list[str]) -> int | None:
    nonstop: int | None = None
    for line in window:
        parsed = _parse_stops(line)
        if parsed is None:
            continue
        if parsed > 0:
            return parsed
        nonstop = parsed
    return nonstop


def _parse_stops(label: str) -> int | None:
    counted = _STOPS_WITH_COUNT.fullmatch(label.strip())
    if counted:
        return int(counted.group(1))
    if any(character.isdigit() for character in label):
        return None
    words = label.split()
    if len(words) == _SHORT_TOKEN - 1:
        return 0
    return None


def _date_range(line: str, country: Country) -> tuple[str, str] | None:
    same = _SAME_MONTH.search(line)
    if same:
        month = month_number(same.group(3), country)
        if month is None:
            return None
        year = int(same.group(4))
        return (_iso(year, month, int(same.group(1))), _iso(year, month, int(same.group(2))))
    cross = _CROSS_MONTH.search(line)
    if cross is None:
        return None
    start_month = month_number(cross.group(2), country)
    end_month = month_number(cross.group(4), country)
    if start_month is None or end_month is None:
        return None
    year = int(cross.group(5))
    start_year = year - 1 if start_month > end_month else year
    return (
        _iso(start_year, start_month, int(cross.group(1))),
        _iso(year, end_month, int(cross.group(3))),
    )


def _iso(year: int, month: int, day: int) -> str:
    return f"{year:04d}-{month:02d}-{day:02d}"
