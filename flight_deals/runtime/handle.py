"""Store fares from one search and send deals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from flight_deals.alerts.format import DealLine, format_deal_message
from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.configuration.settings import Settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.dedupe import deal_fingerprint
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import FareKind, LogLevel, ScrapeStatus
from flight_deals.domain.normalize import cheapest_per_date, split_absurd
from flight_deals.domain.routes import find_target
from flight_deals.domain.types import NormalizedFare, ScrapeResult, TargetPrice
from flight_deals.domain.wording import counted
from flight_deals.errors import NotifierError
from flight_deals.log_event import log_event

_DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class HandleSummary:
    """What one stored search did."""

    deals: int
    detail: str
    outcome: ScrapeStatus
    stored: int


def handle_scrape(
    *,
    destination: str,
    detector: DealDetector,
    display_name: str,
    moment_result: ScrapeResult,
    notifier: TelegramNotifier,
    now: datetime,
    origin: str,
    repository: ObservationRepository,
    settings: Settings,
    targets: tuple[TargetPrice, ...],
) -> HandleSummary:
    """Store sane fares and send at most one message per route."""
    assessed = _assess(moment_result, settings)
    deals = 0
    if assessed[0] == ScrapeStatus.OK:
        deals = _alert(
            assessed[2],
            destination=destination,
            detector=detector,
            display_name=display_name,
            moment=now,
            notifier=notifier,
            origin=origin,
            repository=repository,
            settings=settings,
            targets=targets,
        )
    stored = len(assessed[2]) if assessed[0] == ScrapeStatus.OK else 0
    return HandleSummary(deals=deals, detail=assessed[1], outcome=assessed[0], stored=stored)


def _assess(
    result: ScrapeResult,
    settings: Settings,
) -> tuple[ScrapeStatus, str, tuple[NormalizedFare, ...]]:
    if result.status != ScrapeStatus.OK:
        return result.status, result.detail, ()
    ranked = cheapest_per_date(result.fares)
    minimum, maximum = _bounds(ranked, settings)
    sane, absurd_count = split_absurd(ranked, minimum, maximum)
    if not sane:
        if absurd_count > 0:
            detail = f"{_priced(absurd_count)} outside the accepted range and not stored."
            return ScrapeStatus.ABSURD, detail, ()
        return ScrapeStatus.EMPTY, result.detail, ()
    detail = result.detail
    if absurd_count > 0:
        detail = f"{result.detail} {_priced(absurd_count)} ignored as absurd."
    return ScrapeStatus.OK, detail, tuple(sane)


def _bounds(fares: list[NormalizedFare], settings: Settings) -> tuple[int, int]:
    if fares and all(fare.fare_kind == FareKind.MILES for fare in fares):
        return settings.deal.absurd_minimum_miles, settings.deal.absurd_maximum_miles
    return settings.deal.absurd_minimum_cents, settings.deal.absurd_maximum_cents


def _priced(count: int) -> str:
    if count == 1:
        return "1 price was"
    return f"{counted(count, 'price', 'prices')} were"


def _alert(
    fares: tuple[NormalizedFare, ...],
    *,
    destination: str,
    detector: DealDetector,
    display_name: str,
    moment: datetime,
    notifier: TelegramNotifier,
    origin: str,
    repository: ObservationRepository,
    settings: Settings,
    targets: tuple[TargetPrice, ...],
) -> int:
    _ = destination, origin
    since = as_utc_text(moment - settings.deal.history_window_days * _DAY)
    before = as_utc_text(moment)
    fresh: list[DealLine] = []
    grouped: dict[str, list[NormalizedFare]] = {}
    for fare in fares:
        grouped.setdefault(f"{fare.origin}\n{fare.destination}", []).append(fare)
    for bucket in grouped.values():
        sample = bucket[0]
        history = repository.route_stats(
            sample.origin, sample.destination, sample.currency, since, before
        )
        target = find_target(targets, sample.origin, sample.destination)
        target_cents = None if target is None else target.target_cents
        for fare in bucket:
            decision = detector.evaluate(history, fare.price_cents, target_cents)
            repository.insert_observation(fare)
            if not decision.is_deal:
                continue
            previous = repository.get_alert(deal_fingerprint(fare))
            if not detector.should_alert(previous, fare.price_cents, moment):
                continue
            fresh.append(DealLine(decision=decision, fare=fare))
    if not fresh:
        return 0
    _send(fresh, display_name, moment, notifier, repository, settings)
    return len(fresh)


def _send(
    fresh: list[DealLine],
    display_name: str,
    moment: datetime,
    notifier: TelegramNotifier,
    repository: ObservationRepository,
    settings: Settings,
) -> None:
    by_route: dict[str, list[DealLine]] = {}
    for deal in fresh:
        by_route.setdefault(f"{deal.fare.origin}|{deal.fare.destination}", []).append(deal)
    try:
        for index, deals in enumerate(by_route.values()):
            if index >= settings.deal.maximum_alerts_per_run:
                break
            ordered = sorted(deals, key=lambda deal: (-_score(deal), deal.fare.price_cents))
            shown = ordered[: settings.deal.maximum_alerts_per_run]
            hidden = len(ordered) - len(shown)
            notifier.send_deals(format_deal_message(display_name, shown, hidden, settings.country))
        for deal in fresh:
            repository.save_alert(
                deal_fingerprint(deal.fare), deal.fare.price_cents, as_utc_text(moment)
            )
    except (NotifierError, OSError) as error:
        log_event(
            LogLevel.ERROR,
            "Failed to send the deal alert. The price was stored and the alert will be retried.",
            detail=str(error),
        )


def _score(deal: DealLine) -> float:
    if deal.decision.percent_below is not None:
        return deal.decision.percent_below
    target = deal.decision.target_cents
    if target is not None and target > 0:
        return (target - deal.fare.price_cents) / target
    return 0
