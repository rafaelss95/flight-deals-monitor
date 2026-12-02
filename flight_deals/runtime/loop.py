"""Rotate searches across sources with jitter and backoff."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.browser.pool import BrowserPool
from flight_deals.configuration.airports import Airport
from flight_deals.configuration.countries import country_profile
from flight_deals.configuration.settings import RouteConfiguration, Settings
from flight_deals.database.repository import BackoffRow, HeatRow, ObservationRepository, ProgressRow
from flight_deals.deals.detect import coefficient_of_variation
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.dates import add_days, as_utc_text, iso_date_in_time_zone, next_focus_date
from flight_deals.domain.enums import (
    Cabin,
    Currency,
    DestinationKind,
    LogLevel,
    ScrapeStatus,
    Source,
    is_backoff_status,
    is_readable_status,
)
from flight_deals.domain.routes import build_route_pairs
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.health.monitor import HealthMonitor
from flight_deals.log_event import log_event
from flight_deals.runtime.handle import handle_scrape
from flight_deals.schedule.pick import (
    DueCandidate,
    jittered_milliseconds,
    pick_next_search,
    wait_milliseconds,
)
from flight_deals.scrapers.base import Scraper

_RECENT_PRICES = 6
_SLEEP_STEP_SECONDS = 0.5


@dataclass(frozen=True, slots=True)
class Monitor:
    """Collaborators for one running process."""

    browser: BrowserPool
    detector: DealDetector
    health: HealthMonitor
    notifier: TelegramNotifier
    repository: ObservationRepository
    routes: RouteConfiguration
    scrapers: tuple[Scraper, ...]
    settings: Settings


def run_monitor(monitor: Monitor, is_stopped: Callable[[], bool]) -> None:
    """Search until ``is_stopped`` returns true."""
    last_source: str | None = None
    log_event(
        LogLevel.INFO,
        "Monitor started.",
        routes=len(_pairs(monitor)),
        scrapers=",".join(scraper.source.value for scraper in monitor.scrapers),
    )
    while not is_stopped():
        last_source = run_cycle(monitor, last_source, is_stopped)


def run_cycle(
    monitor: Monitor, last_source: str | None, is_stopped: Callable[[], bool]
) -> str | None:
    """Run at most one search, then sleep."""
    moment = datetime.now(UTC)
    candidates = _candidates(monitor, moment)
    blocked = {
        scraper.source.value: monitor.repository.get_backoff(scraper.source.value).next_allowed_at
        for scraper in monitor.scrapers
    }
    picked = pick_next_search(candidates, moment, last_source, blocked)
    if picked is None:
        _sleep(wait_milliseconds(candidates, blocked, moment) / 1000, is_stopped)
        return last_source
    scraper = next(item for item in monitor.scrapers if item.source.value == picked.scraper_id)
    request = _request(monitor.settings, picked, moment)
    log_event(
        LogLevel.INFO, f"Searching {scraper.display_name} {request.origin}", date=request.focus_date
    )
    result = _search(monitor, scraper, request)
    summary = handle_scrape(
        destination=request.destination or DestinationKind.ANYWHERE.value,
        detector=monitor.detector,
        display_name=scraper.display_name,
        moment_result=result,
        notifier=monitor.notifier,
        now=datetime.now(UTC),
        origin=request.origin,
        repository=monitor.repository,
        settings=monitor.settings,
        targets=monitor.routes.targets,
    )
    finished = datetime.now(UTC)
    monitor.health.record(scraper, result, finished)
    _remember_heat(monitor, request, finished, found_deal=summary.deals > 0)
    _remember_progress(monitor, scraper, request, summary.outcome, finished)
    _remember_backoff(monitor, scraper.source, summary.outcome, finished)
    _sleep(_delay_seconds(monitor.settings), is_stopped)
    return scraper.source.value


def _search(monitor: Monitor, scraper: Scraper, request: SearchRequest) -> ScrapeResult:
    try:
        found = monitor.browser.with_page(lambda page: scraper.search(request, page))
    except (OSError, RuntimeError) as error:
        return ScrapeResult(
            detail=str(error), fares=(), html_snapshot=None, status=ScrapeStatus.ERROR
        )
    if isinstance(found, ScrapeResult):
        return found
    return ScrapeResult(
        detail="search returned nothing", fares=(), html_snapshot=None, status=ScrapeStatus.ERROR
    )


def _pairs(monitor: Monitor) -> list[tuple[Airport, Airport]]:
    return build_route_pairs(monitor.routes.origins, monitor.routes.destinations_of_interest)


def _candidates(monitor: Monitor, moment: datetime) -> list[DueCandidate]:
    candidates: list[DueCandidate] = []
    now_text = as_utc_text(moment)
    for scraper in monitor.scrapers:
        for origin, destination in _pairs(monitor):
            progress = monitor.repository.get_progress(
                scraper.source.value, origin.code.value, destination.code.value
            )
            heat = monitor.repository.get_heat(origin.code.value, destination.code.value)
            hot = heat is not None and heat.hot_until is not None and heat.hot_until > now_text
            candidates.append(
                DueCandidate(
                    destination=destination.code.value,
                    focus_date=None if progress is None else progress.focus_date,
                    hot=hot,
                    next_due_at=None if progress is None else progress.next_due_at,
                    origin=origin.code.value,
                    scraper_id=scraper.source.value,
                ),
            )
        if not scraper.covers_anywhere:
            continue
        for origin in monitor.routes.origins:
            progress = monitor.repository.get_progress(
                scraper.source.value,
                origin.code.value,
                DestinationKind.ANYWHERE.value,
            )
            candidates.append(
                DueCandidate(
                    destination=DestinationKind.ANYWHERE.value,
                    focus_date=None if progress is None else progress.focus_date,
                    hot=False,
                    next_due_at=None if progress is None else progress.next_due_at,
                    origin=origin.code.value,
                    scraper_id=scraper.source.value,
                ),
            )
    return candidates


def _request(settings: Settings, candidate: DueCandidate, moment: datetime) -> SearchRequest:
    today = iso_date_in_time_zone(moment, settings.schedule.time_zone)
    window_start = add_days(today, 1)
    window_end = add_days(today, settings.schedule.date_horizon_days)
    focus = candidate.focus_date
    if focus is None or focus < window_start or focus > window_end:
        focus = window_start
    destination = (
        None if candidate.destination == DestinationKind.ANYWHERE else candidate.destination
    )
    return SearchRequest(
        adults=settings.adults,
        cabin=Cabin.ECONOMY,
        currency=_currency(settings),
        destination=destination,
        focus_date=focus,
        locale=_locale(settings),
        observed_at=moment,
        origin=candidate.origin,
        window_end=window_end,
        window_start=window_start,
    )


def _currency(settings: Settings) -> Currency:
    return Currency(country_profile(settings.country).currency.value)


def _locale(settings: Settings) -> str:
    return country_profile(settings.country).language_tag


def _remember_progress(
    monitor: Monitor,
    scraper: Scraper,
    request: SearchRequest,
    outcome: ScrapeStatus,
    moment: datetime,
) -> None:
    destination = request.destination or DestinationKind.ANYWHERE.value
    hot = False
    if request.destination is not None:
        heat = monitor.repository.get_heat(request.origin, request.destination)
        hot = (
            heat is not None and heat.hot_until is not None and heat.hot_until > as_utc_text(moment)
        )
    interval = (
        monitor.settings.schedule.hot_interval_minutes
        if hot
        else monitor.settings.schedule.normal_interval_minutes
    )
    focus = request.focus_date
    if is_readable_status(outcome):
        stride = (
            monitor.settings.schedule.calendar_stride_days
            if scraper.covers_flexible_dates
            else monitor.settings.schedule.date_stride_days
        )
        focus = next_focus_date(
            request.focus_date, request.window_start, request.window_end, stride
        )
    delay = jittered_milliseconds(
        interval * 60_000, monitor.settings.schedule.jitter_ratio, random.random()
    )
    monitor.repository.save_progress(
        ProgressRow(
            destination=destination,
            focus_date=focus,
            last_checked_at=as_utc_text(moment),
            last_status=outcome.value,
            next_due_at=as_utc_text(moment + timedelta(milliseconds=delay)),
            origin=request.origin,
            scraper_id=scraper.source.value,
        ),
    )


def _remember_heat(
    monitor: Monitor,
    request: SearchRequest,
    moment: datetime,
    *,
    found_deal: bool,
) -> None:
    if request.destination is None:
        return
    prices = monitor.repository.recent_daily_prices(
        request.origin,
        request.destination,
        request.currency,
        _RECENT_PRICES,
    )
    volatile = (coefficient_of_variation(prices) or 0) >= monitor.settings.deal.volatility_threshold
    if not found_deal and not volatile:
        return
    until = as_utc_text(moment + timedelta(hours=monitor.settings.schedule.hot_duration_hours))
    current = monitor.repository.get_heat(request.origin, request.destination)
    if current is not None and current.hot_until is not None and current.hot_until > until:
        return
    monitor.repository.save_heat(
        HeatRow(destination=request.destination, hot_until=until, origin=request.origin)
    )


def _remember_backoff(
    monitor: Monitor, source: Source, outcome: ScrapeStatus, moment: datetime
) -> None:
    current = monitor.repository.get_backoff(source.value)
    if is_backoff_status(outcome):
        streak = current.blocked_streak + 1
        raw = min(
            monitor.settings.schedule.backoff_maximum_milliseconds,
            monitor.settings.schedule.backoff_base_milliseconds * 2 ** (streak - 1),
        )
        delay = jittered_milliseconds(raw, monitor.settings.schedule.jitter_ratio, random.random())
        monitor.repository.save_backoff(
            BackoffRow(
                blocked_streak=streak,
                next_allowed_at=as_utc_text(moment + timedelta(milliseconds=delay)),
                scraper_id=source.value,
            ),
        )
        return
    monitor.repository.save_backoff(
        BackoffRow(blocked_streak=0, next_allowed_at=None, scraper_id=source.value)
    )


def _delay_seconds(settings: Settings) -> float:
    span = max(
        0,
        settings.schedule.maximum_delay_milliseconds - settings.schedule.minimum_delay_milliseconds,
    )
    milliseconds = settings.schedule.minimum_delay_milliseconds + random.randint(0, span)
    return milliseconds / 1000


def _sleep(seconds: float, is_stopped: Callable[[], bool]) -> None:
    remaining = seconds
    while remaining > 0 and not is_stopped():
        step = min(_SLEEP_STEP_SECONDS, remaining)
        time.sleep(step)
        remaining -= step
