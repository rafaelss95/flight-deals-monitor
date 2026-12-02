"""Deal detection, dedupe, health streaks, and the database."""

from datetime import UTC, datetime, timedelta

import pytest

from flight_deals.alerts.format import DealLine, format_broken_message, format_deal_message
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import build_settings, validate_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.dedupe import PriorAlert, deal_fingerprint, is_new_alert
from flight_deals.deals.detect import (
    DealInput,
    HistoryPoint,
    HistorySummary,
    coefficient_of_variation,
    evaluate_deal,
)
from flight_deals.domain.enums import (
    Cabin,
    Currency,
    DealReason,
    FareKind,
    HealthStatus,
    ScrapeStatus,
    Source,
)
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.types import FareDraft
from flight_deals.errors import ConfigError
from flight_deals.health.tracker import apply_outcome, fresh_health


def _history() -> HistorySummary:
    points = tuple(
        HistoryPoint(depart_date=f"2027-03-{index:02d}", price_cents=100_000)
        for index in range(1, 11)
    )
    return HistorySummary(
        newest_observed_at="2026-11-20T00:00:00+00:00",
        oldest_observed_at="2026-11-01T00:00:00+00:00",
        points=points,
    )


def _deal(price: int, history: HistorySummary, target: int | None) -> object:
    return evaluate_deal(
        DealInput(
            history=history,
            minimum_history_span_days=7,
            minimum_samples=8,
            price_cents=price,
            target_cents=target,
            threshold=0.3,
        ),
    )


def test_thirty_percent_below_average() -> None:
    exact = _deal(70_000, _history(), None)
    assert exact.reason is DealReason.BELOW_AVERAGE
    assert exact.is_deal
    almost = _deal(70_100, _history(), None)
    assert almost.reason is DealReason.ABOVE_THRESHOLD
    assert not almost.is_deal


def test_thin_history_and_absolute_cap() -> None:
    thin = HistorySummary(
        newest_observed_at="2026-11-02T00:00:00+00:00",
        oldest_observed_at="2026-11-01T00:00:00+00:00",
        points=_history().points[:3],
    )
    short = _deal(10_000, thin, None)
    assert short.reason is DealReason.INSUFFICIENT_HISTORY
    empty = HistorySummary(newest_observed_at=None, oldest_observed_at=None, points=())
    capped = _deal(50_000, empty, 60_000)
    assert capped.reason is DealReason.BELOW_TARGET
    both = _deal(70_000, _history(), 80_000)
    assert both.reason is DealReason.BELOW_AVERAGE_AND_TARGET


def test_volatility_and_realert() -> None:
    assert coefficient_of_variation([100, 100, 100]) == 0
    assert coefficient_of_variation([100, 200]) > 0.15
    assert coefficient_of_variation([100]) is None
    moment = datetime(2026, 12, 2, 15, tzinfo=UTC)
    assert is_new_alert(None, 100, moment, 0.05, 180)
    previous = PriorAlert(alerted_at="2026-12-02T12:00:00+00:00", price_cents=100_00)
    assert not is_new_alert(previous, 100_00, moment, 0.05, 180)
    later = moment + timedelta(hours=4)
    assert is_new_alert(previous, 9_000, later, 0.05, 180)


def test_health_breaks_after_three_and_recovers() -> None:
    moment = datetime(2026, 12, 2, 12, tzinfo=UTC)
    state = fresh_health("latam")
    state = apply_outcome(state, ScrapeStatus.BLOCKED, "403", moment, 3).state
    state = apply_outcome(state, ScrapeStatus.EMPTY, "no price", moment, 3).state
    assert state.status is HealthStatus.OK
    broken = apply_outcome(state, ScrapeStatus.MALFORMED, "html changed", moment, 3)
    assert broken.became_broken
    assert broken.state.status is HealthStatus.BROKEN
    again = apply_outcome(broken.state, ScrapeStatus.BLOCKED, "403", moment, 1)
    assert not again.became_broken
    recovered = apply_outcome(broken.state, ScrapeStatus.OK, "ok", moment, 3)
    assert recovered.recovered
    empty_page = apply_outcome(state, ScrapeStatus.NO_AVAILABILITY, "none", moment, 2)
    assert empty_page.state.consecutive_failures == 0


def test_repository_round_trip() -> None:
    repository = ObservationRepository.open(":memory:")
    fare = normalize_fare(
        FareDraft(
            airlines=("Azul",),
            currency=Currency.BRL,
            depart_date="2027-04-02",
            destination="REC",
            displayed_price="R$ 600",
            fare_kind=FareKind.CASH,
            observed_at="2026-12-09T15:00:00+00:00",
            origin="GRU",
            price_cents=60_000,
            return_date=None,
            source=Source.GOOGLE_FLIGHTS,
            stops=0,
            url="https://example.test",
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert fare is not None
    repository.insert_observation(fare)
    stats = repository.route_stats(
        "GRU",
        "REC",
        Currency.BRL,
        "2026-01-01T00:00:00+00:00",
        "2027-01-01T00:00:00+00:00",
    )
    assert stats.points[0].price_cents == 60_000
    fingerprint = deal_fingerprint(fare)
    assert repository.get_alert(fingerprint) is None
    repository.save_alert(fingerprint, fare.price_cents, fare.observed_at)
    assert repository.get_alert(fingerprint) is not None
    message = format_deal_message(
        "Google Flights",
        [DealLine(decision=_deal(60_000, _history(), None), fare=fare)],
        0,
        Country.BRAZIL,
    )
    assert "GRU" in message
    assert "Broken source" in format_broken_message(
        consecutive_failures=3,
        detail="403",
        display_name="Azul",
        incident_id="abc",
        outcome=ScrapeStatus.BLOCKED,
    )
    repository.close()


def test_settings_reject_a_bad_threshold() -> None:
    settings = build_settings()
    assert settings.deal.percent_below_average == 0.3
    bad = validate_settings(settings)
    assert bad.adults == 1
    with pytest.raises(ConfigError):
        validate_settings(
            type(settings)(
                adults=0,
                browser=settings.browser,
                cabin=settings.cabin,
                country=settings.country,
                deal=settings.deal,
                schedule=settings.schedule,
                scrapers=settings.scrapers,
                smoke=settings.smoke,
            ),
        )
