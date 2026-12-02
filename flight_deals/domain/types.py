"""Shapes that move between the scraper, the database, and the alerter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flight_deals.domain.enums import Cabin, Currency, FareKind, ScrapeStatus, Source, TripKind


@dataclass(frozen=True, slots=True)
class NormalizedFare:
    """A price that was read from a page and checked against the displayed text."""

    airlines: tuple[str, ...]
    cabin: Cabin
    currency: Currency
    depart_date: str
    destination: str
    displayed_price: str
    fare_kind: FareKind
    observed_at: str
    origin: str
    price_cents: int
    return_date: str | None
    source: Source
    stops: int | None
    url: str


@dataclass(frozen=True, slots=True)
class ScrapeResult:
    """What one visit to a site produced."""

    detail: str
    fares: tuple[NormalizedFare, ...]
    html_snapshot: str | None
    status: ScrapeStatus


@dataclass(frozen=True, slots=True)
class SearchRequest:
    """One search the scheduler asks a scraper to run."""

    adults: int
    cabin: Cabin
    currency: Currency
    destination: str | None
    fare_kind: FareKind
    focus_date: str
    locale: str
    observed_at: datetime
    origin: str
    return_date: str | None
    trip: TripKind
    window_end: str
    window_start: str


@dataclass(frozen=True, slots=True)
class TargetPrice:
    """Optional absolute cap for one origin and destination."""

    destination: str
    origin: str
    target_cents: int


@dataclass(frozen=True, slots=True)
class FareDraft:
    """Unchecked fare a parser wants to accept."""

    airlines: tuple[str, ...]
    currency: Currency
    depart_date: str
    destination: str
    displayed_price: str
    fare_kind: FareKind
    observed_at: str
    origin: str
    price_cents: int
    return_date: str | None
    source: Source
    stops: int | None
    url: str
