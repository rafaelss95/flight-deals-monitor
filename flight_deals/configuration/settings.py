"""Process settings. Edit this module and redeploy to change the pace or the caps."""

from __future__ import annotations

from dataclasses import dataclass

from flight_deals.configuration.airports import Airport, resolve_airport
from flight_deals.configuration.countries import Country
from flight_deals.domain.enums import Cabin, Source
from flight_deals.domain.types import TargetPrice
from flight_deals.errors import ConfigError

_MINIMUM_ADULTS = 1
_RATIO_EXCLUSIVE_MAX = 1.0

# Airports this install watches. Any IATA code is valid. Edit the tuples and redeploy.
ORIGIN_CODES: tuple[str, ...] = ("AJU", "BSB", "CGH", "GIG", "GRU", "SDU", "VCP")
DESTINATION_CODES: tuple[str, ...] = (
    "AJU",
    "AMS",
    "ASU",
    "BEL",
    "BOG",
    "BSB",
    "BVB",
    "CDG",
    "CGB",
    "CGH",
    "CGR",
    "CNF",
    "CWB",
    "EZE",
    "FCO",
    "FLN",
    "FOR",
    "GIG",
    "GRU",
    "GYN",
    "JFK",
    "JPA",
    "LHR",
    "LIM",
    "LIS",
    "MAD",
    "MAO",
    "MCO",
    "MCP",
    "MIA",
    "MVD",
    "NAT",
    "PMW",
    "POA",
    "PVH",
    "RBR",
    "REC",
    "SCL",
    "SDU",
    "SLZ",
    "SSA",
    "THE",
    "VCP",
    "VIE",
    "VIX",
    "WAW",
)


@dataclass(frozen=True, slots=True)
class BrowserSettings:
    """How Chromium is launched."""

    headless: bool
    navigation_timeout_milliseconds: int


@dataclass(frozen=True, slots=True)
class DealSettings:
    """When a stored price becomes an alert."""

    absurd_maximum_cents: int
    absurd_minimum_cents: int
    history_window_days: int
    maximum_alerts_per_run: int
    minimum_history_span_days: int
    minimum_realert_minutes: int
    minimum_samples: int
    percent_below_average: float
    realert_drop_ratio: float
    volatility_threshold: float


@dataclass(frozen=True, slots=True)
class ScheduleSettings:
    """How often each route is opened."""

    backoff_base_milliseconds: int
    backoff_maximum_milliseconds: int
    calendar_stride_days: int
    date_horizon_days: int
    date_stride_days: int
    failure_threshold: int
    hot_duration_hours: int
    hot_interval_minutes: int
    jitter_ratio: float
    maximum_delay_milliseconds: int
    minimum_delay_milliseconds: int
    normal_interval_minutes: int
    time_zone: str


@dataclass(frozen=True, slots=True)
class ScraperToggle:
    """Whether one source is visited."""

    enabled: bool


@dataclass(frozen=True, slots=True)
class SmokeSettings:
    """The route used by the smoke command."""

    days_ahead: int
    destination: str
    origin: str


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything the process is constructed with, apart from secrets."""

    adults: int
    browser: BrowserSettings
    cabin: Cabin
    country: Country
    deal: DealSettings
    schedule: ScheduleSettings
    scrapers: dict[Source, ScraperToggle]
    smoke: SmokeSettings


@dataclass(frozen=True, slots=True)
class RouteConfiguration:
    """Origins, destinations, anywhere searches, and optional caps."""

    destinations_of_interest: tuple[Airport, ...]
    origins: tuple[Airport, ...]
    search_anywhere: bool
    targets: tuple[TargetPrice, ...]


def build_settings() -> Settings:
    """Return the shipped settings after validation."""
    return validate_settings(
        Settings(
            adults=1,
            browser=BrowserSettings(headless=True, navigation_timeout_milliseconds=45_000),
            cabin=Cabin.ECONOMY,
            country=Country.BRAZIL,
            deal=DealSettings(
                absurd_maximum_cents=8_000_000,
                absurd_minimum_cents=2_000,
                history_window_days=180,
                maximum_alerts_per_run=5,
                minimum_history_span_days=7,
                minimum_realert_minutes=180,
                minimum_samples=8,
                percent_below_average=0.3,
                realert_drop_ratio=0.05,
                volatility_threshold=0.15,
            ),
            schedule=ScheduleSettings(
                backoff_base_milliseconds=60_000,
                backoff_maximum_milliseconds=900_000,
                calendar_stride_days=45,
                date_horizon_days=365,
                date_stride_days=7,
                failure_threshold=3,
                hot_duration_hours=48,
                hot_interval_minutes=15,
                jitter_ratio=0.25,
                maximum_delay_milliseconds=45_000,
                minimum_delay_milliseconds=20_000,
                normal_interval_minutes=60,
                time_zone="America/Sao_Paulo",
            ),
            scrapers={source: ScraperToggle(enabled=True) for source in Source},
            smoke=SmokeSettings(days_ahead=90, destination="REC", origin="GRU"),
        ),
    )


def build_routes() -> RouteConfiguration:
    """Return the routes this install watches. Edit the code tuples to change them."""
    return RouteConfiguration(
        destinations_of_interest=tuple(resolve_airport(code) for code in DESTINATION_CODES),
        origins=tuple(resolve_airport(code) for code in ORIGIN_CODES),
        search_anywhere=True,
        targets=(),
    )


def validate_settings(value: Settings) -> Settings:
    """Raise ``ConfigError`` when a number is outside the accepted range."""
    if value.adults < _MINIMUM_ADULTS:
        message = "adults must be at least 1"
        raise ConfigError(message)
    ratio = value.deal.percent_below_average
    if ratio <= 0 or ratio >= _RATIO_EXCLUSIVE_MAX:
        message = "percent_below_average must be a fraction between 0 and 1"
        raise ConfigError(message)
    if value.deal.absurd_minimum_cents >= value.deal.absurd_maximum_cents:
        message = "absurd price bounds are reversed"
        raise ConfigError(message)
    return value
