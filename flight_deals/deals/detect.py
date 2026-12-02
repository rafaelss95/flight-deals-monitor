"""Compare a price with the route's learned average and an optional cap."""

from __future__ import annotations

import math
from dataclasses import dataclass

from flight_deals.domain.dates import span_days
from flight_deals.domain.enums import DealReason


@dataclass(frozen=True, slots=True)
class HistoryPoint:
    """Lowest stored price for one departure date."""

    depart_date: str
    price_cents: int


@dataclass(frozen=True, slots=True)
class HistorySummary:
    """Samples used to learn a route."""

    newest_observed_at: str | None
    oldest_observed_at: str | None
    points: tuple[HistoryPoint, ...]


@dataclass(frozen=True, slots=True)
class DealDecision:
    """Whether one price should be sent."""

    average_cents: int | None
    is_deal: bool
    percent_below: float | None
    reason: DealReason
    sample_count: int
    span_days: int | None
    target_cents: int | None


@dataclass(frozen=True, slots=True)
class DealInput:
    """Numbers the detector needs for one price."""

    history: HistorySummary
    minimum_history_span_days: int
    minimum_samples: int
    price_cents: int
    target_cents: int | None
    threshold: float


def evaluate_deal(command: DealInput) -> DealDecision:
    """Decide if ``command.price_cents`` is a deal."""
    sample_count = len(command.history.points)
    average = _average(command.history.points)
    span = _span(command.history)
    mature = _mature(sample_count, span, command)
    percent_below = _percent_below(mature=mature, average=average, price_cents=command.price_cents)
    below_average = percent_below is not None and percent_below >= command.threshold
    below_target = command.target_cents is not None and command.price_cents <= command.target_cents
    return DealDecision(
        average_cents=average,
        is_deal=below_average or below_target,
        percent_below=percent_below,
        reason=_reason(below_average=below_average, below_target=below_target, mature=mature),
        sample_count=sample_count,
        span_days=span,
        target_cents=command.target_cents,
    )


_MINIMUM_POINTS = 2


def coefficient_of_variation(values: tuple[int, ...] | list[int]) -> float | None:
    """Return the coefficient of variation, or ``None`` when it is undefined."""
    if len(values) < _MINIMUM_POINTS:
        return None
    average = _mean(values)
    if average <= 0:
        return None
    variance = sum((value - average) ** 2 for value in values) / len(values)
    return math.sqrt(variance) / average


def _reason(*, below_average: bool, below_target: bool, mature: bool) -> DealReason:
    if below_average and below_target:
        return DealReason.BELOW_AVERAGE_AND_TARGET
    if below_average:
        return DealReason.BELOW_AVERAGE
    if below_target:
        return DealReason.BELOW_TARGET
    if not mature:
        return DealReason.INSUFFICIENT_HISTORY
    return DealReason.ABOVE_THRESHOLD


def _average(points: tuple[HistoryPoint, ...]) -> int | None:
    if not points:
        return None
    return round(_mean([point.price_cents for point in points]))


def _span(history: HistorySummary) -> int | None:
    if history.oldest_observed_at is None or history.newest_observed_at is None:
        return None
    return span_days(history.oldest_observed_at, history.newest_observed_at)


def _mature(sample_count: int, span: int | None, command: DealInput) -> bool:
    return (
        sample_count >= command.minimum_samples
        and span is not None
        and span >= command.minimum_history_span_days
    )


def _percent_below(*, mature: bool, average: int | None, price_cents: int) -> float | None:
    if not mature or average is None or average <= 0:
        return None
    return (average - price_cents) / average


def _mean(values: tuple[int, ...] | list[int]) -> float:
    if not values:
        message = "mean of an empty list"
        raise ValueError(message)
    return sum(values) / len(values)
