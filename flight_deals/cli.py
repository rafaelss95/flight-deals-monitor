"""Command line: smoke, once, health, and the long-running monitor."""

from __future__ import annotations

import os
import signal
import sys
from datetime import UTC, datetime
from typing import assert_never

from flight_deals.application import create_monitor
from flight_deals.browser.pool import BrowserPool
from flight_deals.configuration.countries import country_profile
from flight_deals.configuration.settings import Settings, build_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.domain.dates import add_days, iso_date_in_time_zone
from flight_deals.domain.enums import (
    Cabin,
    Command,
    CommandFlag,
    Currency,
    FareKind,
    LogLevel,
    ScrapeStatus,
    SmokeScope,
    Source,
    TripKind,
    parse_command,
    parse_command_flag,
    parse_source,
)
from flight_deals.domain.money import format_money
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.log_event import log_event
from flight_deals.runtime.loop import run_monitor
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.page import BrowserPage
from flight_deals.scrapers.registry import create_scrapers, enabled_scrapers, find_scraper


def main(argv: list[str] | None = None) -> int:
    """Run the command in ``argv`` (defaults to the process arguments)."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    raw = arguments[0] if arguments else None
    command = parse_command(raw)
    if command is None:
        sys.stdout.write(
            "Usage:\n"
            "  flight-deals smoke google-flights\n"
            "  flight-deals smoke all\n"
            "  flight-deals once --source google-flights --origin CDG "
            "--destination JFK --date 2027-03-16\n"
            "  flight-deals health\n"
            "  flight-deals\n",
        )
        return 1 if raw else 0
    match command:
        case Command.HEALTH:
            return run_health()
        case Command.ONCE:
            return run_once(arguments[1:])
        case Command.SMOKE:
            return run_smoke(arguments[1:])
        case _ as unreachable:
            assert_never(unreachable)


def run_process() -> None:
    """Run until the process is signalled to stop."""
    stopped = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopped
        stopped = True
        log_event(LogLevel.INFO, "Stopping the monitor.")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    monitor = create_monitor(dict(os.environ), _database_path())
    try:
        run_monitor(monitor, lambda: stopped)
    finally:
        monitor.repository.close()


def run_health() -> int:
    """Print stored health rows."""
    repository = ObservationRepository.open(_database_path())
    try:
        rows = repository.list_health()
    finally:
        repository.close()
    if not rows:
        sys.stdout.write("No searches recorded yet.\n")
        return 0
    for row in rows:
        outcome = "-" if row.last_outcome is None else row.last_outcome.value
        detail = row.last_detail or ""
        sys.stdout.write(
            f"{row.scraper_id}\t{row.status.value}\tfailures={row.consecutive_failures}\t{outcome}\t{detail}\n",
        )
    return 0


def run_smoke(arguments: list[str]) -> int:
    """Open the smoke route on one source, or every enabled source."""
    settings = build_settings()
    available = enabled_scrapers(create_scrapers(settings.country), settings.scrapers)
    token = arguments[0] if arguments else Source.GOOGLE_FLIGHTS.value
    selected = _select(token, available)
    if selected is None:
        return 1
    failed = 0
    pool = BrowserPool(settings.browser)
    for scraper in selected:
        request = _smoke_request(settings)

        def search(
            page: BrowserPage,
            scraper: Scraper = scraper,
            request: SearchRequest = request,
        ) -> ScrapeResult:
            return scraper.search(request, page)

        result = pool.with_page(search)
        sys.stdout.write(f"\n---------- {scraper.display_name} ----------\n")
        if not isinstance(result, ScrapeResult):
            failed += 1
            continue
        cheapest = min(result.fares, key=lambda fare: fare.price_cents, default=None)
        price = None if cheapest is None else format_money(cheapest.price_cents, settings.country)
        line = (
            f"{scraper.source.value} {result.status.value} "
            f"fares={len(result.fares)} price={price} {result.detail}\n"
        )
        sys.stdout.write(line)
        if result.status != ScrapeStatus.OK or not result.fares:
            failed += 1
    return 1 if failed else 0


def run_once(arguments: list[str]) -> int:
    """Run one search described by flags."""
    settings = build_settings()
    flags = _flags(arguments)
    source = parse_source(flags.get(CommandFlag.SOURCE, Source.GOOGLE_FLIGHTS.value))
    available = enabled_scrapers(create_scrapers(settings.country), settings.scrapers)
    if source is None:
        sys.stdout.write("Unknown source.\n")
        return 1
    scraper = find_scraper(available, source)
    if scraper is None:
        sys.stdout.write("Source is disabled.\n")
        return 1
    request = _once_request(settings, flags)
    pool = BrowserPool(settings.browser)

    def search(page: BrowserPage) -> ScrapeResult:
        return scraper.search(request, page)

    result = pool.with_page(search)
    if not isinstance(result, ScrapeResult):
        return 1
    sys.stdout.write(f"{result.status.value} {len(result.fares)} {result.detail}\n")
    if result.status == ScrapeStatus.OK and result.fares:
        return 0
    return 1


def _select(token: str, available: tuple[Scraper, ...]) -> tuple[Scraper, ...] | None:
    scrapers = available
    match token:
        case SmokeScope.ALL:
            return scrapers
        case _:
            source = parse_source(token)
            if source is None:
                sys.stdout.write(f"Unknown scraper: {token}\n")
                return None
            found = find_scraper(scrapers, source)
            if found is None:
                sys.stdout.write(f"Unknown scraper: {token}\n")
                return None
            return (found,)


def _smoke_request(settings: Settings) -> SearchRequest:
    today = iso_date_in_time_zone(datetime.now(UTC), settings.schedule.time_zone)
    focus = add_days(today, settings.smoke.days_ahead)
    return SearchRequest(
        adults=settings.adults,
        cabin=Cabin.ECONOMY,
        currency=_currency(settings),
        destination=settings.smoke.destination,
        fare_kind=FareKind.CASH,
        focus_date=focus,
        locale=country_profile(settings.country).language_tag,
        observed_at=datetime.now(UTC),
        origin=settings.smoke.origin,
        return_date=None,
        trip=TripKind.ONE_WAY,
        window_end=add_days(today, settings.schedule.date_horizon_days),
        window_start=add_days(today, 1),
    )


def _once_request(settings: Settings, flags: dict[CommandFlag, str]) -> SearchRequest:
    today = iso_date_in_time_zone(datetime.now(UTC), settings.schedule.time_zone)
    return SearchRequest(
        adults=settings.adults,
        cabin=Cabin.ECONOMY,
        currency=_currency(settings),
        destination=flags.get(CommandFlag.DESTINATION, settings.smoke.destination),
        fare_kind=FareKind.CASH,
        focus_date=flags.get(CommandFlag.DATE, add_days(today, settings.smoke.days_ahead)),
        locale=country_profile(settings.country).language_tag,
        observed_at=datetime.now(UTC),
        origin=flags.get(CommandFlag.ORIGIN, settings.smoke.origin),
        return_date=None,
        trip=TripKind.ONE_WAY,
        window_end=add_days(today, settings.schedule.date_horizon_days),
        window_start=add_days(today, 1),
    )


def _currency(settings: Settings) -> Currency:
    return Currency(country_profile(settings.country).currency.value)


def _flags(arguments: list[str]) -> dict[CommandFlag, str]:
    found: dict[CommandFlag, str] = {}
    index = 0
    while index < len(arguments):
        token = arguments[index]
        if token.startswith("--") and index + 1 < len(arguments):
            flag = parse_command_flag(token[2:])
            if flag is not None:
                found[flag] = arguments[index + 1]
            index += 2
            continue
        index += 1
    return found


def _database_path() -> str:
    value = os.environ.get("DATABASE_PATH", "").strip()
    return value or "data/flight-deals.sqlite"
